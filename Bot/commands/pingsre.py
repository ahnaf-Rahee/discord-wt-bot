import time
import discord
from discord.ext import commands
from discord import app_commands

from logging_setup import get_logger

logger = get_logger("bot.commands.pingsre")

COOLDOWN_SECONDS = 20 * 60  # 20 minutes, matches Riley Bot's cooldown

# In-memory cooldown tracker: (guild_id, role_id) -> last used timestamp.
# Resets if the bot restarts — acceptable since a 20 min cooldown is short-lived.
_last_used: dict[tuple[int, int], float] = {}


class PingSRECommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="pingsre", description="Ping a role to call people in for a session")
    @app_commands.describe(
        role    = "The role to ping",
        message = "Custom message to include",
    )
    async def pingsre(self, interaction: discord.Interaction, role: discord.Role, message: str):
        key = (interaction.guild_id, role.id)
        now = time.time()
        last = _last_used.get(key)

        if last is not None:
            elapsed = now - last
            if elapsed < COOLDOWN_SECONDS:
                remaining_minutes = int((COOLDOWN_SECONDS - elapsed) / 60) + 1
                await interaction.response.send_message(
                    f"This was used recently — try again in {remaining_minutes} minute(s).",
                    ephemeral=True,
                )
                return

        _last_used[key] = now

        embed = discord.Embed(
            title       = f"📢 {interaction.user.display_name} is calling {role.name}!",
            description = message,
            colour      = discord.Colour.red(),
        )
        embed.set_footer(text="Use /queue to sign up")

        await interaction.response.send_message(content=role.mention, embed=embed)
        logger.info(f"pingsre used by {interaction.user} for role {role.name} in guild {interaction.guild_id}")


async def setup(bot):
    await bot.add_cog(PingSRECommands(bot))