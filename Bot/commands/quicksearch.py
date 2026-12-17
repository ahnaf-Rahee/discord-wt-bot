import discord
from discord.ext import commands
from discord import app_commands

import db
from services import calculate_kd
from logging_setup import get_logger

logger = get_logger("bot.commands.quicksearch")


class QuickSearchCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="quicksearch", description="Quick look up an enemy player's stats before a match")
    @app_commands.describe(player="The enemy player's exact in-game username")
    async def quicksearch(self, interaction: discord.Interaction, player: str):
        await interaction.response.defer()

        try:
            player_data = db.get_player(player.strip())

            if player_data is None:
                await interaction.followup.send(
                    embed=discord.Embed(
                        title="Player not found",
                        description=(
                            f"**{player}** isn't in the database yet.\n\n"
                            "Run `/player_lookup` on them first, then try `/quicksearch` again."
                        ),
                        colour=discord.Colour.red(),
                    )
                )
                return

            kills, deaths, kd = calculate_kd(
                player_data.get("air_kills"), player_data.get("ground_kills"), player_data.get("naval_kills"),
                player_data.get("total_battles"), player_data.get("total_victories"),
            )

            embed = discord.Embed(
                title       = f"🔍 Scouting: {player_data['username']}",
                description = "Career stats — no live match data yet.",
                colour      = discord.Colour.dark_gold(),
            )
            embed.add_field(name="Level", value=str(player_data.get("level") or 0), inline=True)
            embed.add_field(name="Win Rate", value=f"{player_data.get('win_rate') or 0:.1f}%", inline=True)
            embed.add_field(name="K/D", value=str(kd), inline=True)
            embed.add_field(name="Battles", value=f"{player_data.get('total_battles') or 0:,}", inline=True)
            embed.add_field(name="Kills", value=f"{kills:,}", inline=True)
            embed.add_field(name="Deaths", value=f"{deaths:,}", inline=True)

            embed.set_footer(text="Live 'last match' data will replace this once Reporter Agent is active")

            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"/quicksearch failed for '{player}': {e}", exc_info=True)
            await interaction.followup.send(f"❌ Error:\n```{e}```")


async def setup(bot):
    await bot.add_cog(QuickSearchCommands(bot))