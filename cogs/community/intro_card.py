import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm
from core.logger import log_event

class IntroModal(discord.ui.Modal, title="🔥 Campfire Intro Card"):
    name_age = discord.ui.TextInput(label="Name | Age | Nickname", placeholder="e.g. Sammi | 20 | Sam", max_length=100, required=True)
    country_dms = discord.ui.TextInput(label="Country & DMs Status", placeholder="e.g. India | Open / Ask First / Closed", max_length=100, required=True)
    likes_dislikes = discord.ui.TextInput(label="Likes | Dislikes", placeholder="Likes: Coding, Music | Dislikes: Spam", style=discord.TextStyle.paragraph, max_length=300, required=True)
    hobbies = discord.ui.TextInput(label="Hobbies", placeholder="e.g. Gaming, Reading Webnovels", style=discord.TextStyle.paragraph, max_length=250, required=True)
    extra = discord.ui.TextInput(label="Extra (Optional)", placeholder="Anything else...", style=discord.TextStyle.paragraph, max_length=250, required=False)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        cfg = get_guild_config(interaction.guild.id)
        intro_channel_id = cfg.get("intro_channel_id")
        intro_channel = interaction.guild.get_channel(intro_channel_id) if intro_channel_id else interaction.channel

        na_parts = [p.strip() for p in self.name_age.value.split("|")]
        name_val = na_parts[0] if len(na_parts) > 0 and na_parts[0] else interaction.user.display_name
        age_val = na_parts[1] if len(na_parts) > 1 and na_parts[1] else "—"
        nick_val = na_parts[2] if len(na_parts) > 2 and na_parts[2] else interaction.user.display_name

        cd_parts = [p.strip() for p in self.country_dms.value.split("|")]
        country_val = cd_parts[0] if len(cd_parts) > 0 and cd_parts[0] else self.country_dms.value
        dms_val = cd_parts[1] if len(cd_parts) > 1 and cd_parts[1] else "Ask First"

        ld_parts = [p.strip() for p in self.likes_dislikes.value.split("|")]
        likes_val = ld_parts[0].replace("Likes:", "").strip() if len(ld_parts) > 0 else self.likes_dislikes.value
        dislikes_val = ld_parts[1].replace("Dislikes:", "").strip() if len(ld_parts) > 1 else "—"

        hobbies_clean = " ".join(self.hobbies.value.strip().splitlines())
        extra_clean = " ".join(self.extra.value.strip().splitlines()) if self.extra.value else "—"

        formatted_intro = (
            f"༶•┈┈⛧┈♛ ᶦⁿᵗʳᵒ ♛┈⛧┈┈•༶\n"
            f"✰ 𝙉𝙖𝙢𝙚 : {name_val}\n"
            f"✰ 𝘼𝙜𝙚 : {age_val}\n"
            f"✰ 𝘾𝙤𝙪𝙣𝙩𝙧𝙮 : {country_val}\n"
            f"✰ 𝙇𝙞𝙠𝙚𝙨 : {likes_val}\n"
            f"✰ 𝘿𝙞𝙨𝙡𝙞𝙠𝙚𝙨 : {dislikes_val}\n"
            f"✰ 𝙃𝙤𝙗𝙗𝙞𝙚𝙨 : {hobbies_clean}\n"
            f"✰ 𝘿𝙈𝙨 : {dms_val}\n"
            f"✰ 𝙉𝙞𝙘𝙠𝙣𝙖𝙢𝙚𝙨 : {nick_val}\n"
            f"✰ 𝙀𝙭𝙩𝙧𝙖 : {extra_clean}"
        )

        embed = discord.Embed(description=formatted_intro, color=discord.Color.orange())
        embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)
        embed.set_footer(text=f"User ID: {interaction.user.id}")

        user_id_str = str(interaction.user.id)
        existing_msg_id = cfg["user_intros"].get(user_id_str)

        if existing_msg_id:
            try:
                old_msg = await intro_channel.fetch_message(existing_msg_id)
                await old_msg.edit(content=interaction.user.mention, embed=embed)
                await interaction.followup.send("✅ Your existing intro card has been updated!", ephemeral=True)
                return
            except discord.NotFound:
                pass

        new_msg = await intro_channel.send(content=interaction.user.mention, embed=embed)
        cfg["user_intros"][user_id_str] = new_msg.id

        sticky_id = cfg.get("intro_sticky_msg_id")
        if sticky_id:
            try:
                old_sticky = await intro_channel.fetch_message(sticky_id)
                await old_sticky.delete()
            except (discord.NotFound, discord.HTTPException):
                pass

        sticky_embed = discord.Embed(
            title="📝 Introduce Yourself!",
            description="Click the button below to fill out your aesthetic intro card.",
            color=discord.Color.dark_orange()
        )
        new_sticky = await intro_channel.send(embed=sticky_embed, view=IntroButtonView())
        cfg["intro_sticky_msg_id"] = new_sticky.id
        update_guild_config(interaction.guild.id, cfg)

        log_event(interaction.guild.name, "INTRO", f"Posted intro card for {interaction.user}", interaction.guild.id)
        await interaction.followup.send(f"🔥 Your intro has been posted in {intro_channel.mention}!", ephemeral=True)

class IntroButtonView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="📝 Fill / Edit Intro Form", style=discord.ButtonStyle.primary, custom_id="ember_open_intro_modal")
    async def open_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(IntroModal())

class EmbedBuilderModal(discord.ui.Modal, title="📢 Custom Embed Post"):
    embed_title = discord.ui.TextInput(label="Embed Title", max_length=150, required=True)
    embed_body = discord.ui.TextInput(label="Embed Message", style=discord.TextStyle.paragraph, max_length=2000, required=True)

    def __init__(self, target_channel: discord.TextChannel):
        super().__init__()
        self.target_channel = target_channel

    async def on_submit(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title=self.embed_title.value.strip(),
            description=self.embed_body.value.strip(),
            color=discord.Color.orange()
        )
        await self.target_channel.send(embed=embed)
        await interaction.response.send_message(f"✅ Posted embed in {self.target_channel.mention}!", ephemeral=True)

class EmbedLaunchView(discord.ui.View):
    def __init__(self, channel: discord.TextChannel):
        super().__init__(timeout=60)
        self.channel = channel

    @discord.ui.button(label="✍️ Write Embed Message", style=discord.ButtonStyle.primary)
    async def launch(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(EmbedBuilderModal(self.channel))

class IntroCardCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="setupintro")
    @ember_perm("setupintro", console_only=True)
    async def setup_intro(self, ctx: commands.Context, channel: discord.TextChannel):
        cfg = get_guild_config(ctx.guild.id)
        old_sticky_id = cfg.get("intro_sticky_msg_id")
        if old_sticky_id:
            try:
                old_msg = await channel.fetch_message(old_sticky_id)
                await old_msg.delete()
            except (discord.NotFound, discord.HTTPException):
                pass

        sticky_embed = discord.Embed(
            title="📝 Introduce Yourself!",
            description="Click the button below to fill out your aesthetic intro card.",
            color=discord.Color.dark_orange()
        )
        msg = await channel.send(embed=sticky_embed, view=IntroButtonView())
        cfg["intro_channel_id"] = channel.id
        cfg["intro_sticky_msg_id"] = msg.id
        update_guild_config(ctx.guild.id, cfg)
        await ctx.send(f"✅ Deployed Intro Card button in {channel.mention}.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="embed")
    @ember_perm("embed")
    async def send_embed_cmd(self, ctx: commands.Context, channel: discord.TextChannel):
        await ctx.send(f"Click below to compose your embed for {channel.mention}:", view=EmbedLaunchView(channel))

async def setup(bot: commands.Bot):
    bot.add_view(IntroButtonView())
    await bot.add_cog(IntroCardCog(bot))
