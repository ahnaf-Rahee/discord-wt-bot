import sys
import json
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import discord
from discord.ext import commands
from discord.ext import tasks

import db
from logging_setup import get_logger
logger = get_logger("bot.main")

import asyncio
from Scraper import Scraper_Player, Scraper_Squadron

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    config = json.load(f)

TOKEN    = config["BOT_TOKEN"]
GUILD_ID = config.get("DEV_GUILD_ID", 0)

intents = discord.Intents.default()
intents.message_content = True
intents.members         = True

bot = commands.Bot(command_prefix="!", intents=intents)
db.init_db()

async def load_commands():
    commands_dir = Path(__file__).parent / "commands"
    for file in sorted(commands_dir.glob("*.py")):
        if file.name.startswith("_"):
            continue
        try:
            await bot.load_extension(f"commands.{file.stem}")
            logger.info(f"Loaded: commands.{file.stem}")
        except Exception as e:
            logger.error(f"Failed to load commands.{file.stem}: {e}", exc_info=True)


@bot.event
async def on_ready():
    await load_commands()
    
    if GUILD_ID:
        guild = discord.Object(id=GUILD_ID)
        bot.tree.copy_global_to(guild=guild)
        synced = await bot.tree.sync(guild=guild)
        logger.info(f"DEV: Synced {len(synced)} command(s) to guild {GUILD_ID}")
    else:
        synced = await bot.tree.sync()
        logger.info(f"PROD: Synced {len(synced)} command(s) globally")

    logger.info(f"Logged in as {bot.user} (ID: {bot.user.id})")
    for command in synced:
        logger.info(f"  - {command.name}: {command.description}")

    if not post_notifications.is_running(): 
            post_notifications.start()

    if not refresh_tracked_data.is_running():
        refresh_tracked_data.start()

@bot.event
async def on_error(event, *args, **kwargs):
    logger.exception(f"Unhandled error in event: {event}")


@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error):
    logger.error(f"Command error: {error}")

    if interaction.response.is_done():
        await interaction.followup.send("Something went wrong. This has been logged.", ephemeral=True)
    else:
        await interaction.response.send_message("Something went wrong. This has been logged.", ephemeral=True)


@tasks.loop(minutes=2)
async def post_notifications():
    pending = db.get_unposted_notifications()

    for note in pending:
        targets = db.get_settings_by_squadron(note["squadron_tag"])

        for target in targets:
            channel_id = (
                target.get("session_channel_id")
                if note["kind"] == "session"
                else target.get("tracking_channel_id")
            )
            if not channel_id:
                continue
 
            channel = bot.get_channel(channel_id)
            if channel is None:
                continue
 
            colour = discord.Colour.blue() if note["kind"] == "session" else discord.Colour.gold()
            embed = discord.Embed(title=note["title"], description=note["body"], colour=colour)
 
            try:
                await channel.send(embed=embed)
            except discord.HTTPException as e:
                logger.error(f"Failed to post notification {note['id']}: {e}")
 
        db.mark_notification_posted(note["id"])

REFRESH_INTERVAL_HOURS = config.get("REFRESH_INTERVAL_HOURS", 4)

@tasks.loop(hours=REFRESH_INTERVAL_HOURS)
async def refresh_tracked_data():
    logger.info("Scheduled refresh starting....")

    usernames = db.get_all_player_usernames()
    for username in usernames:
        try:
            await asyncio.to_thread(Scraper_Player.get_player_info, username)
            logger.info(f"Refreshed player: {username}")
        except Exception as e:
            logger.error(f"Scheduled refresh failed for player: '{username}': {e}")

    squadron_names = db.get_all_squadron_names()
    for name in squadron_names:
        try:
            await asyncio.to_thread(Scraper_Squadron.get_squadron_info, name)
            logger.info(f"Refreshed squadron: {name}")
        except Exception as e:
            logger.error(f"Scheduled refresh failed for squadron '{name}': {e}")

    logger.info(f"Scheduled refresh complete — {len(usernames)} player(s), {len(squadron_names)} squadron(s)")
        

bot.run(TOKEN)