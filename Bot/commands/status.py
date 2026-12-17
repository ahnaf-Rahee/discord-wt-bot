import discord
from discord.ext import commands
from discord import app_commands


class StatusCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="status", description="Show the bot's status (admin only)")
    @app_commands.checks.has_permissions(administrator=True)
    async def status(self, interaction: discord.Interaction):
        latency = self.bot.latency * 1000
        await interaction.response.send_message(
            f"Bot latency: {latency:.2f} ms", ephemeral=True
        )

    @status.error
    async def status_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message(
                "This command is admin-only.", ephemeral=True
            )


async def setup(bot):
    await bot.add_cog(StatusCommands(bot))