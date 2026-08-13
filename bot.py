import os
import json
import base64

import discord
from discord import app_commands
from discord.ext import tasks
from playwright.async_api import async_playwright

DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]
PANEL_URL = os.environ.get("PANEL_URL", "https://justrunmy.app/panel/application/28633/")
CONFIG_PATH = "config.json"


def load_config():
    try:
        with open(CONFIG_PATH, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_config(cfg):
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=2)


def get_storage_state():
    b64 = os.environ.get("STORAGE_STATE_B64")
    if not b64:
        raise RuntimeError("STORAGE_STATE_B64 env var is not set.")
    return json.loads(base64.b64decode(b64).decode("utf-8"))


async def reset_timer():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            context = await browser.new_context(storage_state=get_storage_state())
            page = await context.new_page()
            await page.goto(PANEL_URL, wait_until="networkidle", timeout=30000)

            # If the saved cookies are dead, JustRunMy.App bounces us to a login page.
            if "/id/" in page.url or "/Account/Login" in page.url:
                return False, (
                    "Session expired — re-export cookies with Cookie-Editor, "
                    "re-run cookies_to_state.py and encode_state.py, and update "
                    "STORAGE_STATE_B64 on Railway."
                )

            # This is a Blazor Server app (SignalR), so wait for the button to be
            # genuinely interactive rather than clicking right after navigation.
            reset_button = page.get_by_role("button", name="Reset timer")
            await reset_button.wait_for(state="visible", timeout=20000)

            await reset_button.click()
            await page.wait_for_timeout(2500)

            return True, "Reset timer clicked successfully."
        except Exception as e:
            return False, f"Error: {e}"
        finally:
            await browser.close()


intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)


@tree.command(name="setchannel", description="Set the channel for timer reset success/failure messages")
@app_commands.checks.has_permissions(manage_guild=True)
async def setchannel(interaction: discord.Interaction, channel: discord.TextChannel):
    cfg = load_config()
    cfg[str(interaction.guild_id)] = channel.id
    save_config(cfg)
    await interaction.response.send_message(
        f"✅ Timer reset results will be posted in {channel.mention}.", ephemeral=True
    )


@tree.command(name="forcereset", description="Immediately trigger a timer reset (doesn't wait for the daily schedule)")
@app_commands.checks.has_permissions(manage_guild=True)
async def forcereset(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    success, message = await reset_timer()
    emoji = "✅" if success else "❌"
    await interaction.followup.send(f"{emoji} {message}")


@tasks.loop(hours=24)
async def daily_reset():
    print("Running scheduled timer reset...")
    success, message = await reset_timer()
    print(success, message)

    cfg = load_config()
    if not cfg:
        print("No channel configured yet — run /setchannel in Discord.")
        return

    emoji = "✅" if success else "❌"
    for channel_id in cfg.values():
        channel = client.get_channel(channel_id)
        if channel is None:
            try:
                channel = await client.fetch_channel(channel_id)
            except Exception as e:
                print(f"Failed to fetch channel {channel_id}: {e}")
                continue
        try:
            await channel.send(f"{emoji} **AMB Tracker timer reset** — {message}")
        except Exception as e:
            print(f"Failed to post to channel {channel_id}: {e}")


@client.event
async def on_ready():
    await tree.sync()
    print(f"Logged in as {client.user}")
    if not daily_reset.is_running():
        daily_reset.start()


client.run(DISCORD_TOKEN)
