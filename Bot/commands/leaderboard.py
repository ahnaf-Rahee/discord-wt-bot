import discord
from discord.ext import commands
from discord import app_commands

import db
from logging_setup import get_logger
import chart_generator

logger = get_logger("bot.commands.leaderboard")


class LeaderboardCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="leaderboard", description="Show ranked squadrons this bot has tracked, by clan rating")
    async def leaderboard(self, interaction: discord.Interaction):
        await interaction.response.defer()

        try:
            ranked = db.get_all_squadrons_ranked()

            if not ranked:
                await interaction.followup.send(
                    "❌ No squadrons tracked yet. Run `/squadron_lookup` on a few first."
                )
                return

            top = ranked[:15]

            settings = db.get_settings_by_guild(interaction.guild_id)
            own_tag  = settings.get("squadron_tag") if settings else None

            total_members = sum(s.get("member_count") or 0 for s in ranked)
            avg_rating    = round(sum(s.get("clan_rating") or 0 for s in ranked) / len(ranked))

            embed = discord.Embed(
                title       = "🏆 Squadron leaderboard",
                description = f"{len(ranked)} squadron(s) tracked · avg rating `{avg_rating:,}`",
                colour      = discord.Colour.gold(),
            )

            podium = []
            for i, s in enumerate(ranked[:3], start=1):
                medal = ["🥇", "🥈", "🥉"][i - 1]
                podium.append(f"{medal} **[{s.get('tag') or '??'}]** — `{s.get('clan_rating') or 0:,}` pts")
            embed.add_field(name="Top 3", value="\n".join(podium), inline=False)

            embed.add_field(name="👥 Total members", value=f"`{total_members:,}`", inline=True)
            embed.add_field(name="📈 Highest",       value=f"`{ranked[0].get('clan_rating') or 0:,}`", inline=True)
            embed.add_field(name="📉 Lowest",        value=f"`{ranked[-1].get('clan_rating') or 0:,}`", inline=True)

            if own_tag:
                own_index = next((i for i, s in enumerate(ranked) if s.get("tag") == own_tag), None)
                if own_index is not None:
                    own  = ranked[own_index]
                    rank = own_index + 1
                    pin  = [f"**Rank #{rank}** of {len(ranked)} — `{own.get('clan_rating', 0):,}` pts"]
                    if own_index > 0:
                        ahead = ranked[own_index - 1]
                        gap   = (ahead.get("clan_rating") or 0) - (own.get("clan_rating") or 0)
                        pin.append(f"`{gap:,}` behind [{ahead.get('tag')}] at #{rank - 1}")
                    else:
                        pin.append("Top of the tracked list 🎉")
                    if own_index < len(ranked) - 1:
                        behind = ranked[own_index + 1]
                        lead   = (own.get("clan_rating") or 0) - (behind.get("clan_rating") or 0)
                        pin.append(f"`{lead:,}` ahead of [{behind.get('tag')}] at #{rank + 1}")
                    embed.add_field(name=f"📌 Your squadron — [{own_tag}]", value="\n".join(pin), inline=False)
                else:
                    embed.add_field(
                        name  = f"📌 Your squadron — [{own_tag}]",
                        value = "Not scraped yet — run `/squadron_lookup` on it.",
                        inline = False,
                    )

            embed.set_footer(text="Local leaderboard — only squadrons this bot has scraped")

            background_path = settings.get("aar_background") if settings else None
            chart_file = chart_generator.build_leaderboard_chart(
                tags            = [s.get("tag") or "??" for s in top],
                ratings         = [s.get("clan_rating") or 0 for s in top],
                highlight_tag   = own_tag,
                background_path = background_path,
            )
            embed.set_image(url="attachment://leaderboard.png")

            await interaction.followup.send(embed=embed, file=chart_file)
            
        except Exception as e:
            logger.error(f"/leaderboard failed: {e}", exc_info=True)
            await interaction.followup.send(f"❌ Error:\n```{e}```")


async def setup(bot):
    await bot.add_cog(LeaderboardCommands(bot))