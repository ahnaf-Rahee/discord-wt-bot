import discord
from discord.ext import commands
from discord import app_commands

import db
import chart_generator
from services import calculate_kd
from logging_setup import get_logger

logger = get_logger("bot.commands.comp")


def _marker(a: float, b: float) -> tuple[str, str]:
    if a > b:
        return "🟢", "🔴"
    if b > a:
        return "🔴", "🟢"
    return "🟡", "🟡"


class CompCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="comp", description="Compare two players' stats side by side")
    @app_commands.describe(
        player_one = "First player's exact username",
        player_two = "Second player's exact username",
    )
    async def comp(self, interaction: discord.Interaction, player_one: str, player_two: str):
        await interaction.response.defer()

        try:
            p1 = db.get_player(player_one.strip())
            p2 = db.get_player(player_two.strip())

            missing = [n for n, p in [(player_one, p1), (player_two, p2)] if p is None]
            if missing:
                await interaction.followup.send(
                    embed=discord.Embed(
                        title       = "Player(s) not found",
                        description = (
                            f"Not in the database yet: **{', '.join(missing)}**\n\n"
                            "Run `/player_lookup` on them first, then try `/comp` again."
                        ),
                        colour = discord.Colour.red(),
                    )
                )
                return

            k1, d1, kd1 = calculate_kd(
                p1.get("air_kills"), p1.get("ground_kills"), p1.get("naval_kills"),
                p1.get("total_battles"), p1.get("total_victories"),
            )
            k2, d2, kd2 = calculate_kd(
                p2.get("air_kills"), p2.get("ground_kills"), p2.get("naval_kills"),
                p2.get("total_battles"), p2.get("total_victories"),
            )

            wr1, wr2   = p1.get("win_rate") or 0.0, p2.get("win_rate") or 0.0
            lvl1, lvl2 = p1.get("level") or 0, p2.get("level") or 0
            b1, b2     = p1.get("total_battles") or 0, p2.get("total_battles") or 0

            wins = sum([kd1 > kd2, wr1 > wr2, k1 > k2, b1 > b2])
            if wins > 2:
                verdict = f"**{p1['username']}** leads on {wins} of 4 stats"
            elif wins < 2:
                verdict = f"**{p2['username']}** leads on {4 - wins} of 4 stats"
            else:
                verdict = "Dead even — 2 stats each"

            embed = discord.Embed(
                title       = f"⚔️ {p1['username']}  vs  {p2['username']}",
                description = verdict,
                colour      = discord.Colour.purple(),
            )

            m1, m2 = _marker(kd1, kd2)
            embed.add_field(name="K/D Ratio", value=f"{m1} `{kd1}`  vs  `{kd2}` {m2}", inline=True)

            m1, m2 = _marker(wr1, wr2)
            embed.add_field(name="Win Rate", value=f"{m1} `{wr1:.1f}%`  vs  `{wr2:.1f}%` {m2}", inline=True)

            embed.add_field(name="\u200b", value="\u200b", inline=True)

            m1, m2 = _marker(k1, k2)
            embed.add_field(name="Total Kills", value=f"{m1} `{k1:,}`  vs  `{k2:,}` {m2}", inline=True)

            m1, m2 = _marker(b1, b2)
            embed.add_field(name="Battles", value=f"{m1} `{b1:,}`  vs  `{b2:,}` {m2}", inline=True)

            m1, m2 = _marker(lvl1, lvl2)
            embed.add_field(name="Level", value=f"{m1} `{lvl1}`  vs  `{lvl2}` {m2}", inline=True)

            embed.set_footer(text="🟢 better · 🟡 tied · career stats")

            settings = db.get_settings_by_guild(interaction.guild_id)
            background_path = settings.get("aar_background") if settings else None

            chart_file = chart_generator.build_comparison_chart(
                p1["username"], p2["username"],
                {
                    "K/D Ratio"   : (kd1, kd2),
                    "Win Rate %"  : (wr1, wr2),
                    "Total Kills" : (k1, k2),
                    "Battles"     : (b1, b2),
                },
                background_path = background_path,
            )
            embed.set_image(url="attachment://comparison.png")

            await interaction.followup.send(embed=embed, file=chart_file)

        except Exception as e:
            logger.error(f"/comp failed for '{player_one}' vs '{player_two}': {e}", exc_info=True)
            await interaction.followup.send(f"❌ Error:\n```{e}```")


async def setup(bot):
    await bot.add_cog(CompCommands(bot))