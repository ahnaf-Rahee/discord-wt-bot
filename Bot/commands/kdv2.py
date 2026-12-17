import discord
from discord.ext import commands
from discord import app_commands

import db
import chart_generator
from services import calculate_kd
from logging_setup import get_logger

logger = get_logger("bot.commands.kd")


class KDCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="kd", description="Show K/D stats for all scraped members of a squadron")
    async def kd(self, interaction: discord.Interaction, squadron: str):
        await interaction.response.defer()

        try:
            members = db.get_squadron_members(squadron)

            if not members:
                await interaction.followup.send(
                    f"❌ No members found for **{squadron}**. Run `/squadron_lookup` on it first."
                )
                return

            total_kills = 0
            total_deaths = 0
            scored_members = 0

            embed = discord.Embed(
                title=f"⚔️ {squadron} — K/D Overview",
                description="Career stats for members who have been individually scraped.",
                color=discord.Color.orange(),
            )

            lines = []
            chart_names = []
            chart_kds = []

            for m in members:
                player = db.get_player(m["username"])

                if player is None:
                    lines.append(f"`{m['username']:<20}` — not scraped yet")
                    continue

                kills, deaths, kd = calculate_kd(
                    player.get("air_kills"), player.get("ground_kills"), player.get("naval_kills"),
                    player.get("total_battles"), player.get("total_victories"),
                )

                total_kills += kills
                total_deaths += deaths
                scored_members += 1

                lines.append(f"`{m['username']:<20}` K/D: **{kd}**  ({kills} kills / {deaths} deaths)")
                chart_names.append(m["username"])
                chart_kds.append(kd)

            body = "\n".join(lines)
            if len(body) > 1024:
                body = body[:900] + "\n...(truncated, too many members)"

            embed.add_field(name="Members", value=body or "No data", inline=False)

            squadron_kd = round(total_kills / total_deaths, 2) if total_deaths > 0 else float(total_kills)
            avg_kd      = round(sum(chart_kds) / len(chart_kds), 2) if chart_kds else 0.0
            coverage    = round((scored_members / len(members)) * 100) if members else 0

            embed.add_field(name="👥 Coverage",     value=f"{scored_members}/{len(members)} ({coverage}%)", inline=True)
            embed.add_field(name="⚔️ Squadron K/D", value=f"`{squadron_kd}`", inline=True)
            embed.add_field(name="📊 Average K/D",  value=f"`{avg_kd}`", inline=True)

            if chart_kds:
                best_i  = chart_kds.index(max(chart_kds))
                worst_i = chart_kds.index(min(chart_kds))
                embed.add_field(name="🥇 Best",  value=f"{chart_names[best_i]} — `{chart_kds[best_i]}`", inline=True)
                embed.add_field(name="🥉 Worst", value=f"{chart_names[worst_i]} — `{chart_kds[worst_i]}`", inline=True)
                embed.add_field(name="☠️ Totals", value=f"`{total_kills:,}` / `{total_deaths:,}`", inline=True)

            embed.set_footer(text="Career stats · chart shows top 15 by K/D")

            if chart_names:
                settings = db.get_settings_by_guild(interaction.guild_id)
                background_path = settings.get("aar_background") if settings else None

                chart_file = chart_generator.build_kd_bar_chart(
                    member_names    = chart_names,
                    kd_values       = chart_kds,
                    background_path = background_path,
                )
                embed.set_image(url="attachment://kd_chart.png")
                await interaction.followup.send(embed=embed, file=chart_file)
            else:
                await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"/kd failed for '{squadron}': {e}", exc_info=True)
            await interaction.followup.send(f"❌ Error:\n```{e}```")


async def setup(bot):
    await bot.add_cog(KDCommands(bot))