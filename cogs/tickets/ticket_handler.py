import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.logger import log_event
from cogs.tickets.ticket_actions import TicketControlView

class TicketHandlerCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        if not isinstance(channel, discord.TextChannel):
            return
        cfg = get_guild_config(channel.guild.id)
        if str(channel.id) in cfg.get("active_tickets", {}):
            del cfg["active_tickets"][str(channel.id)]
            update_guild_config(channel.guild.id, cfg)

    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type != discord.InteractionType.component:
            return
        custom_id = interaction.data.get("custom_id", "")
        if not custom_id.startswith("ember_open_ticket:"):
            return

        panel_key = custom_id.split(":", 1)[1]
        guild = interaction.guild
        user = interaction.user
        cfg = get_guild_config(guild.id)

        panel_cfg = cfg.get("tickets", {}).get(panel_key)
        if not panel_cfg:
            await interaction.response.send_message("⚠️ This ticket panel is no longer configured.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        # Check if user already has an open ticket of this type
        for ch_id_str, tdata in list(cfg.get("active_tickets", {}).items()):
            if tdata.get("user_id") == user.id and tdata.get("panel_key") == panel_key:
                existing_ch = guild.get_channel(int(ch_id_str))
                if existing_ch:
                    await interaction.followup.send(f"⚠️ You already have an open ticket: {existing_ch.mention}", ephemeral=True)
                    return
                else:
                    del cfg["active_tickets"][ch_id_str]

        staff_role_id = panel_cfg.get("staff_role_id")
        staff_role = guild.get_role(staff_role_id) if staff_role_id else None

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            ),
            user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            ),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        }
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        for role in guild.roles:
            if role.permissions.administrator:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        prefix = "verify" if panel_cfg.get("type") == "verification" else "ticket"
        safe_name = f"{prefix}-{user.name.lower()[:15]}"
        category = interaction.channel.category

        ticket_ch = await guild.create_text_channel(
            name=safe_name,
            category=category,
            overwrites=overwrites,
            topic=f"{panel_cfg.get('type', 'ticket').title()} ticket for {user} ({user.id})"
        )

        cfg["active_tickets"][str(ticket_ch.id)] = {
            "user_id": user.id,
            "panel_key": panel_key,
            "type": panel_cfg.get("type", "support"),
            "staff_role_id": staff_role_id
        }
        update_guild_config(guild.id, cfg)

        welcome_msg = panel_cfg.get("welcome_msg", "Hello! Staff will be with you shortly.").replace("{user}", user.mention)
        embed = discord.Embed(
            title=panel_cfg.get("panel_title", "🎫 Support Ticket"),
            description=welcome_msg,
            color=discord.Color.orange()
        )
        mention_txt = f"{user.mention} {staff_role.mention}" if staff_role else user.mention
        await ticket_ch.send(content=mention_txt, embed=embed, view=TicketControlView())

        log_event(guild.name, "TICKET", f"Opened #{ticket_ch.name} ({panel_key}) for {user}", guild.id)
        await interaction.followup.send(f"✅ Ticket created: {ticket_ch.mention}", ephemeral=True)

async def setup(bot: commands.Bot):
    bot.add_view(TicketControlView())
    await bot.add_cog(TicketHandlerCog(bot))
