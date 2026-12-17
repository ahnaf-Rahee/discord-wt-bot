import discord
from pathlib import Path
from discord.ext import commands
from discord import app_commands

import db
from logging_setup import get_logger

logger = get_logger("bot.commands.background")

BACKGROUNDS_DIR = Path(__file__).resolve().parent.parent / "backgrounds"
BACKGROUNDS_DIR.mkdir(exist_ok=True)


class BackgroundCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="set_background", description="Set a custom AAR background image for this server (admin only)")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(image="Background image to use behind match report cards (PNG or JPG)")
    async def set_background(self, interaction: discord.Interaction, image: discord.Attachment):
        await interaction.response.defer(ephemeral=True)

        if not image.content_type or not image.content_type.startswith("image/"):
            await interaction.followup.send("That's not an image file. Try again with a PNG or JPG.")
            return

        ext = ".png" if "png" in image.content_type else ".jpg"
        save_path = BACKGROUNDS_DIR / f"{interaction.guild_id}{ext}"

        try:
            await image.save(save_path)
            db.set_background(interaction.guild_id, str(save_path))
            await interaction.followup.send(f"✅ Background saved. It'll show behind future `/replay` cards.")
            logger.info(f"Background set for guild {interaction.guild_id}: {save_path}")
        except Exception as e:
            logger.error(f"Failed to save background for guild {interaction.guild_id}: {e}", exc_info=True)
            await interaction.followup.send(f"❌ Couldn't save that image:\n```{e}```")

    @set_background.error
    async def background_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message("This command is admin-only.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(BackgroundCommands(bot))