import asyncio
import discord
from discord.ext import commands
from utils import get_guild_config, update_guild_config, log_event

class TicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✅ Approve & Verify", style=discord.ButtonStyle.success, custom_id="ember_ticket_approve")
    async def approve_user(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message("🔒 Only staff with **Manage Roles** permission can approve applicants.", ephemeral=True)
            return

        await interaction.response.defer()
        guild = interaction.guild
        cfg = get_guild_config(guild.id)

        applicant_id = None
        for uid, ch_id in list(cfg["active_tickets"].items()):
            if ch_id == interaction.channel.id:
                applicant_id = int(uid)
                del cfg["active_tickets"][uid]
                break

        update_guild_config(guild.id, cfg)

        if not applicant_id:
            await interaction.followup.send("⚠️ Could not locate applicant record for this ticket. Closing channel...")
            await asyncio.sleep(3)
            try:
                await interaction.channel.delete(reason="Ember Ticket Closed (No Applicant Found)")
            except discord.NotFound:
                pass
            return

        member = guild.get_member(applicant_id)
        applicant_role = guild.get_role(cfg["roles"]["applicant"]) if cfg["roles"].get("applicant") else None
        verified_role = guild.get_role(cfg["roles"]["verified"]) if cfg["roles"].get("verified") else None

        if member:
            try:
                if applicant_role and applicant_role in member.roles:
                    await member.remove_roles(applicant_role, reason="Ember Verification Approved")
                if verified_role:
                    await member.add_roles(verified_role, reason="Ember Verification Approved")

                ver_vc_id = cfg["channels"].get("verification_vc")
                if ver_vc_id and member.voice and member.voice.channel and member.voice.channel.id == ver_vc_id:
                    try:
                        await member.move_to(None, reason="Verification complete — removed from Verification VC")
                    except discord.Forbidden:
                        pass

                log_event(guild.name, "VERIFY", f"Approved {member} (by {interaction.user})", guild.id)
            except discord.Forbidden:
                await interaction.followup.send("❌ Missing role hierarchy permissions to swap roles! Move Ember's role higher.")
                return

        setup_cog = interaction.client.get_cog("ServerSetup")
        if setup_cog:
            await setup_cog.refresh_dashboard(guild)

        await interaction.followup.send(f"🎉 Approved by {interaction.user.mention}! Closing ticket in 4 seconds...")
        await asyncio.sleep(4)
        try:
            await interaction.channel.delete(reason="Ember Verification Approved")
        except discord.NotFound:
            pass

    @discord.ui.button(label="❌ Reject / Close", style=discord.ButtonStyle.danger, custom_id="ember_ticket_close")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message("🔒 Only staff can close verification tickets.", ephemeral=True)
            return

        await interaction.response.defer()
        guild = interaction.guild
        cfg = get_guild_config(guild.id)

        for uid, ch_id in list(cfg["active_tickets"].items()):
            if ch_id == interaction.channel.id:
                del cfg["active_tickets"][uid]
                break
        update_guild_config(guild.id, cfg)

        setup_cog = interaction.client.get_cog("ServerSetup")
        if setup_cog:
            await setup_cog.refresh_dashboard(guild)

        log_event(guild.name, "TICKET", f"Closed #{interaction.channel.name} without approval (by {interaction.user})", guild.id)
        await interaction.followup.send("🔒 Closing ticket in 3 seconds...")
        await asyncio.sleep(3)
        try:
            await interaction.channel.delete(reason="Ember Ticket Closed by Staff")
        except discord.NotFound:
            pass


class VerificationPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="👋 Say Hi to Verify", style=discord.ButtonStyle.primary, custom_id="ember_say_hi_verify")
    async def create_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        user = interaction.user
        cfg = get_guild_config(guild.id)

        uid_str = str(user.id)
        existing_ch_id = cfg["active_tickets"].get(uid_str)
        if existing_ch_id:
            existing_ch = guild.get_channel(existing_ch_id)
            if existing_ch:
                await interaction.followup.send(f"⚠️ You already have an open verification ticket: {existing_ch.mention}", ephemeral=True)
                return
            else:
                del cfg["active_tickets"][uid_str]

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
        for role in guild.roles:
            if role.permissions.manage_roles or role.permissions.administrator:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        category = interaction.channel.category
        safe_name = f"verify-{user.name.lower()[:15]}"
        ticket_ch = await guild.create_text_channel(
            name=safe_name,
            category=category,
            overwrites=overwrites,
            topic=f"Verification ticket for {user} ({user.id})"
        )

        cfg["active_tickets"][uid_str] = ticket_ch.id
        update_guild_config(guild.id, cfg)

        ver_vc_id = cfg["channels"].get("verification_vc")
        vc_note = f"\n• You can also join <#{ver_vc_id}> for voice verification." if ver_vc_id else ""

        embed = discord.Embed(
            title="🔥 Campfire Entry Verification",
            description=(
                f"Welcome {user.mention}! Say hi and briefly introduce yourself so staff can verify you.{vc_note}\n\n"
                "**Staff Controls:** Use the buttons below once verified."
            ),
            color=discord.Color.orange()
        )
        await ticket_ch.send(content=user.mention, embed=embed, view=TicketControlView())

        setup_cog = interaction.client.get_cog("ServerSetup")
        if setup_cog:
            await setup_cog.refresh_dashboard(guild)

        log_event(guild.name, "TICKET", f"Opened #{ticket_ch.name} for {user}", guild.id)
        await interaction.followup.send(f"✅ Ticket created: {ticket_ch.mention}", ephemeral=True)


class VerificationCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        if not isinstance(channel, discord.TextChannel):
            return
        cfg = get_guild_config(channel.guild.id)
        changed = False
        for uid, ch_id in list(cfg["active_tickets"].items()):
            if ch_id == channel.id:
                del cfg["active_tickets"][uid]
                changed = True
        if changed:
            update_guild_config(channel.guild.id, cfg)

    async def deploy_panel_from_dashboard(self, interaction: discord.Interaction):
        cfg = get_guild_config(interaction.guild.id)
        ver_ch_id = cfg["channels"].get("verification")

        if not ver_ch_id:
            await interaction.response.send_message("❌ Select a `Verification Channel` first from the Channel dropdown!", ephemeral=True)
            return

        ver_ch = interaction.guild.get_channel(ver_ch_id)
        if not isinstance(ver_ch, discord.TextChannel):
            await interaction.response.send_message("❌ Configured Verification channel no longer exists.", ephemeral=True)
            return

        old_panel_id = cfg.get("verify_panel_msg_id")
        if old_panel_id:
            try:
                old_msg = await ver_ch.fetch_message(old_panel_id)
                await old_msg.delete()
            except (discord.NotFound, discord.HTTPException):
                pass

        embed = discord.Embed(
            title="🏕️ Welcome to the Campfire!",
            description=(
                "To unlock full access to the server, click **👋 Say Hi to Verify** below.\n"
                "A private channel will open where you can greet the staff and get verified."
            ),
            color=discord.Color.orange()
        )
        panel_msg = await ver_ch.send(embed=embed, view=VerificationPanelView())
        cfg["verify_panel_msg_id"] = panel_msg.id
        update_guild_config(interaction.guild.id, cfg)

        log_event(interaction.guild.name, "GUI-SETUP", f"Deployed verification panel in #{ver_ch.name}", interaction.guild.id)
        await interaction.response.send_message(f"✅ Verification panel deployed in {ver_ch.mention}!", ephemeral=True)

async def setup(bot: commands.Bot):
    bot.add_view(VerificationPanelView())
    bot.add_view(TicketControlView())
    await bot.add_cog(VerificationCog(bot))
