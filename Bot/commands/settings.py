import discord
from discord.ext import commands
from discord import app_commands

import db
from logging_setup import get_logger

logger = get_logger("bot.commands.settings")


class SettingsCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="set_squadron", description="Bind this server to a squadron tag (admin only)")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(squadron_tag="The squadron tag this server tracks, e.g. OPAL")
    async def set_squadron(self, interaction: discord.Interaction, squadron_tag: str):
        db.set_server_squadron(interaction.guild_id, squadron_tag.strip())
        await interaction.response.send_message(
            f"✅ This server is now linked to squadron **{squadron_tag}**.", ephemeral=True
        )

    @app_commands.command(name="set_session_channel", description="Set the channel for session auto-posts (admin only)")
    @app_commands.checks.has_permissions(administrator=True)
    async def set_session_channel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        db.set_channel(interaction.guild_id, "session", channel.id)
        await interaction.response.send_message(
            f"✅ Session summaries will now post in {channel.mention}.", ephemeral=True
        )

    @app_commands.command(name="set_tracking_channel", description="Set the channel for join/leave and point updates (admin only)")
    @app_commands.checks.has_permissions(administrator=True)
    async def set_tracking_channel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        db.set_channel(interaction.guild_id, "tracking", channel.id)
        await interaction.response.send_message(
            f"✅ Tracking updates will now post in {channel.mention}.", ephemeral=True
        )

    @set_squadron.error
    @set_session_channel.error
    @set_tracking_channel.error
    async def settings_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message("This command is admin-only.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(SettingsCommands(bot))