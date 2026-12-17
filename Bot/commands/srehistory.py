import discord
from discord.ext import commands
from discord import app_commands

import db
from logging_setup import get_logger

logger = get_logger("bot.commands.srehistory")


class SREHistoryCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="srehistory", description="Show which squadrons a player has been part of")
    @app_commands.describe(player="The player's exact in-game username")
    async def srehistory(self, interaction: discord.Interaction, player: str):
        await interaction.response.defer()

        try:
            history = db.get_squadron_history(player.strip())

            if not history:
                await interaction.followup.send(
                    embed=discord.Embed(
                        title="No history found",
                        description=(
                            f"**{player}** hasn't been seen in any scraped squadron yet.\n\n"
                            "History builds up automatically every time `/squadron_lookup` runs."
                        ),
                        colour=discord.Colour.red(),
                    )
                )
                return

            lines = []
            for i, record in enumerate(history):
                tag        = record.get("squadron_tag") or "?"
                first_seen = (record.get("first_seen") or "")[:10]
                last_seen  = (record.get("last_seen") or "")[:10]
                marker     = "🔹" if i == 0 else "▪️"
                recent_tag = " (most recent)" if i == 0 else ""

                lines.append(f"{marker} **[{tag}]** — {first_seen} → {last_seen}{recent_tag}")

            body = "\n".join(lines)
            if len(body) > 1024:
                body = body[:900] + "\n...(truncated, too many squadrons)"

            embed = discord.Embed(
                title       = f"🕘 Squadron History — {player}",
                description = f"{len(history)} squadron(s) on record",
                colour      = discord.Colour.dark_teal(),
            )
            embed.add_field(name="Timeline", value=body, inline=False)
            embed.set_footer(text="History is kept across squadron changes")

            await interaction.followup.send(embed=embed)    

        except Exception as e:
            logger.error(f"/srehistory failed for '{player}': {e}", exc_info=True)
            await interaction.followup.send(f"❌ Error:\n```{e}```")


async def setup(bot):
    await bot.add_cog(SREHistoryCommands(bot))