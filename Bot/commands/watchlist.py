import discord
from discord.ext import commands
from discord import app_commands

import db
from logging_setup import get_logger

logger = get_logger("bot.commands.watchlist")


class WatchlistCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="watchlist", description="Report or check a player on this server's watchlist")
    @app_commands.describe(
        player = "The player's exact in-game username",
        action = "Report a new concern, or check existing reports",
        reason = "Required if reporting — why this player is being flagged",
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="Check", value="check"),
        app_commands.Choice(name="Report", value="report"),
    ])
    async def watchlist(
        self,
        interaction: discord.Interaction,
        player: str,
        action: app_commands.Choice[str],
        reason: str = None,
    ):
        await interaction.response.defer()

        player = player.strip()

        try:
            if action.value == "report":
                if not reason:
                    await interaction.followup.send(
                        "❌ A reason is required when reporting a player. Try again with `reason:` filled in."
                    )
                    return

                db.add_watchlist_report(
                    guild_id    = interaction.guild_id,
                    username    = player,
                    reported_by = str(interaction.user),
                    reason      = reason,
                )

                embed = discord.Embed(
                    title       = "⚠️ Report Added",
                    description = f"**{player}** has been added to this server's watchlist.",
                    colour      = discord.Colour.orange(),
                )
                embed.add_field(name="Reason", value=reason, inline=False)
                embed.set_footer(text=f"Reported by {interaction.user.display_name}")

                await interaction.followup.send(embed=embed)
                logger.info(f"Watchlist report added for '{player}' by {interaction.user} in guild {interaction.guild_id}")

            else:  # check
                reports = db.get_watchlist_reports(interaction.guild_id, player)

                if not reports:
                    embed = discord.Embed(
                        title       = "✅ No Reports Found",
                        description = f"**{player}** has no watchlist reports on this server.",
                        colour      = discord.Colour.green(),
                    )
                else:
                    lines = []
                    for r in reports[:10]:
                        date = (r.get("reported_at") or "")[:10]
                        lines.append(f"**{date}** — {r['reason']}\n_reported by {r['reported_by']}_")

                    body = "\n\n".join(lines)
                    if len(body) > 1024:
                        body = body[:950] + "\n...(older reports truncated)"

                    embed = discord.Embed(
                        title       = f"⚠️ {len(reports)} Report(s) Found",
                        description = f"**{player}** has been reported to this server's watchlist.",
                        colour      = discord.Colour.red(),
                    )
                    embed.add_field(name="Reports", value=body, inline=False)
                    embed.set_footer(text="Check with your commander before accepting into the squadron")

                await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"/watchlist failed for '{player}': {e}", exc_info=True)
            await interaction.followup.send(f"❌ Error:\n```{e}```")


async def setup(bot):
    await bot.add_cog(WatchlistCommands(bot))