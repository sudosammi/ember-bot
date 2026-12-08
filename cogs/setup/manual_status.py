import discord
from discord.ext import commands
from core.database import get_guild_config
from core.checks import ember_perm

class ManualStatusCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="serverinfo", aliases=["svrinfo"], description="View detailed server statistics and info")
    @ember_perm("serverinfo", console_only=False)
    async def server_info(self, ctx: commands.Context):
        guild = ctx.guild
        humans = sum(1 for m in guild.members if not m.bot)
        bots = sum(1 for m in guild.members if m.bot)
        online = sum(1 for m in guild.members if m.status != discord.Status.offline)
        created_ts = int(guild.created_at.timestamp())

        embed = discord.Embed(
            title=f"🏰 {guild.name} — Server Info",
            color=discord.Color.orange()
        )
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        embed.add_field(
            name="👑 Owner & ID",
            value=f"• **Owner:** {guild.owner.mention if guild.owner else 'Unknown'}\n• **Server ID:** `{guild.id}`\n• **Created:** <t:{created_ts}:R>",
            inline=False
        )
        embed.add_field(
            name="👥 Members",
            value=f"• **Total:** `{guild.member_count}`\n• **Humans:** `{humans}` | **Bots:** `{bots}`\n• **Online:** `{online}`",
            inline=True
        )
        embed.add_field(
            name="💬 Channels & Roles",
            value=f"• **Text:** `{len(guild.text_channels)}` | **Voice:** `{len(guild.voice_channels)}`\n• **Roles:** `{len(guild.roles) - 1}`\n• **Boosts:** `Level {guild.premium_tier} ({guild.premium_subscription_count})`",
            inline=True
        )
        await ctx.send(embed=embed)

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="embermanual", aliases=["embercmd"], description="View all Ember commands and usage syntax")
    @ember_perm("embermanual", console_only=True)
    async def ember_manual(self, ctx: commands.Context):
        embed = discord.Embed(
            title="📖 Ember v1.2.16 Complete Command Manual",
            description="Supports both `?` prefix and `/` commands. Unauthorized users are silently ignored.",
            color=discord.Color.orange()
        )
        embed.add_field(
            name="👑 Root & Whitelists (Owner / Ember Bypass)",
            value=(
                "• `?bypassember @user` / `?unbypassember @user` — Full root & bypass access *(Server Owner only)*\n"
                "• `?permaccess <cmd> <@role>` / `?permrevoke` / `?permlist` — Role command access\n"
                "• `?wllist` (`?shields`) — View all whitelisted & shielded users\n"
                "• `?banwl` / `?unbanwl` | `?mutewl` / `?unmutewl` | `?kickwl` / `?unkickwl`\n"
                "• `?modwl @user` / `?unmodwl @user` — Full moderation bypass shield\n"
                "• `?wlticket @user` / `?unwlticket @user` | `?reset` — 3-step factory reset"
            ),
            inline=False
        )
        embed.add_field(
            name="🔨 Moderation & Purge",
            value=(
                "• `?mute @user <mins> [reason]` / `?unmute @user`\n"
                "• `?kick @user [reason]` / `?ban @user [reason]` / `?unban <id|name>`\n"
                "• `?warn @user <reason>` / `?warnings @user`\n"
                "• `?purge <1-100> [#ch]` | `?purge bot [#ch]` | `?purge all [#ch]` *(Owner)*"
            ),
            inline=False
        )
        embed.add_field(
            name="⚙️ Channels, Lockdown, Voice & Roles",
            value=(
                "• `?lock [#ch]` / `?unlock [#ch]` | `?lockdown` / `?unlockdown` *(Server-wide)*\n"
                "• `?lockvc [#vc]` / `?unlockvc [#vc]` / `?setonlylistenvc [#vc]`\n"
                "• `?wlchannel @role [#ch]` / `?unwlchannel @role [#ch]`\n"
                "• `?mediachannel [#ch]` / `?slowmode <sec> [#ch]` / `?embed #ch`\n"
                "• `?autorole <human|bot> @role` / `?giverole` / `?removerole` / `?nick`\n"
                "• `?setvc #vc` / `?vcmanager @user`"
            ),
            inline=False
        )
        embed.add_field(
            name="🎫 Tickets, Info & Utilities",
            value=(
                "• `?setticket [#ch]` — Deploy editable ticket panel (`⚙️ Edit Panel`)\n"
                "• `?editticket [#ch]` / `?tickethistory @user`\n"
                "• `?serverinfo` (`?svrinfo`) | `?userinfo [@user]` (`?ui`) | `?av [@user]` | `?afk [reason]`\n"
                "• `?setupintro #ch` | `?emberstatus` | `?upgrade` | `?embersetup`"
            ),
            inline=False
        )
        await ctx.send(embed=embed)

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="emberstatus", description="Inspect Ember v1.2.16 system diagnostics")
    @ember_perm("emberstatus", console_only=True)
    async def ember_status(self, ctx: commands.Context):
        guild = ctx.guild
        cfg = get_guild_config(guild.id)

        try:
            import nacl
            nacl_ok = "✅"
        except ImportError:
            nacl_ok = "❌"

        try:
            import davey
            davey_ok = "✅"
        except ImportError:
            davey_ok = "❌"

        vc_id = cfg.get("verification_vc_id")
        if vc_id:
            if guild.voice_client and guild.voice_client.is_connected() and guild.voice_client.channel.id == vc_id:
                vc_status = f"🟢 Deafened in <#{vc_id}>"
            else:
                vc_status = f"🟡 Disconnected (<#{vc_id}>)"
        else:
            vc_status = "⚪ Not Set"

        ar = cfg.get("autoroles", {})
        embed = discord.Embed(title="📊 Ember v1.2.16 System Diagnostics", color=discord.Color.orange())
        embed.add_field(
            name="Core & Voice",
            value=(
                f"• **Latency:** `{round(self.bot.latency * 1000)}ms`\n"
                f"• **Voice Libs:** PyNaCl {nacl_ok} | Davey {davey_ok}\n"
                f"• **24/7 VC:** {vc_status}\n"
                f"• **Root Bypass Users:** `{len(cfg.get('ember_bypass', []))}` | **Ticket Panels:** `{len(cfg.get('tickets', {}))}`"
            ),
            inline=False
        )
        embed.add_field(
            name="Auto-Roles & Guards",
            value=(
                f"• **Human AutoRole:** {'<@&' + str(ar['human']) + '>' if ar.get('human') else '—'}\n"
                f"• **Bot AutoRole:** {'<@&' + str(ar['bot']) + '>' if ar.get('bot') else '—'}\n"
                f"• **Locked Channels:** `{len(cfg.get('locked_channels', []))}` | **Media-Only:** `{len(cfg.get('media_channels', []))}`"
            ),
            inline=False
        )
        await ctx.send(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(ManualStatusCog(bot))
