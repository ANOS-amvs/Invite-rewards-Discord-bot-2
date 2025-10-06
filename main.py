import discord
from discord.ext import commands
import json
import os
from datetime import datetime

intents = discord.Intents.default()
intents.members = True
intents.invites = True
intents.guilds = True
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

invites = {}
user_invites = {}

INVITE_DATA_FILE = 'invite_data.json'

ROLE_THRESHOLDS = [
    {"count": 1, "role_name": "Inviter"},
    {"count": 5, "role_name": "Recruiter"},
    {"count": 10, "role_name": "Ambassador"},
    {"count": 25, "role_name": "Elite Recruiter"},
    {"count": 50, "role_name": "Legendary Inviter"}
]

def load_invite_data():
    global user_invites
    if os.path.exists(INVITE_DATA_FILE):
        with open(INVITE_DATA_FILE, 'r') as f:
            user_invites = json.load(f)
    else:
        user_invites = {}

def save_invite_data():
    with open(INVITE_DATA_FILE, 'w') as f:
        json.dump(user_invites, f, indent=2)

async def update_invites(guild):
    guild_invites = await guild.invites()
    invites[guild.id] = {invite.code: invite for invite in guild_invites}

def get_user_invite_count(guild_id, user_id):
    guild_id_str = str(guild_id)
    user_id_str = str(user_id)
    
    if guild_id_str not in user_invites:
        return 0
    
    if user_id_str not in user_invites[guild_id_str]:
        return 0
    
    return user_invites[guild_id_str][user_id_str]["count"]

def increment_user_invites(guild_id, user_id):
    guild_id_str = str(guild_id)
    user_id_str = str(user_id)
    
    if guild_id_str not in user_invites:
        user_invites[guild_id_str] = {}
    
    if user_id_str not in user_invites[guild_id_str]:
        user_invites[guild_id_str][user_id_str] = {"count": 0, "invited_users": []}
    
    user_invites[guild_id_str][user_id_str]["count"] += 1
    save_invite_data()
    
    return user_invites[guild_id_str][user_id_str]["count"]

async def assign_roles(member, invite_count):
    guild = member.guild
    
    appropriate_role = None
    for threshold in sorted(ROLE_THRESHOLDS, key=lambda x: x["count"], reverse=True):
        if invite_count >= threshold["count"]:
            appropriate_role = threshold
            break
    
    all_invite_roles = []
    for threshold in ROLE_THRESHOLDS:
        role = discord.utils.get(guild.roles, name=threshold["role_name"])
        if role:
            all_invite_roles.append(role)
    
    roles_to_remove = []
    for role in all_invite_roles:
        if role in member.roles:
            if appropriate_role is None or role.name != appropriate_role["role_name"]:
                roles_to_remove.append(role)
    
    if roles_to_remove:
        await member.remove_roles(*roles_to_remove)
        print(f"Removed roles {[r.name for r in roles_to_remove]} from {member.name}")
    
    if appropriate_role:
        role = discord.utils.get(guild.roles, name=appropriate_role["role_name"])
        if role and role not in member.roles:
            await member.add_roles(role)
            print(f"Assigned role {appropriate_role['role_name']} to {member.name}")

@bot.event
async def on_ready():
    print(f'{bot.user} is now online!')
    print(f'Bot is in {len(bot.guilds)} guild(s)')
    
    load_invite_data()
    
    for guild in bot.guilds:
        await update_invites(guild)
    
    print('Invite tracking initialized!')

@bot.event
async def on_invite_create(invite):
    await update_invites(invite.guild)

@bot.event
async def on_invite_delete(invite):
    await update_invites(invite.guild)

@bot.event
async def on_member_join(member):
    guild = member.guild
    
    new_invites = await guild.invites()
    
    if guild.id in invites:
        old_invites = invites[guild.id]
        
        for new_invite in new_invites:
            if new_invite.code in old_invites:
                old_invite = old_invites[new_invite.code]
                
                if new_invite.uses > old_invite.uses:
                    inviter = new_invite.inviter
                    
                    invite_count = increment_user_invites(guild.id, inviter.id)
                    
                    guild_id_str = str(guild.id)
                    inviter_id_str = str(inviter.id)
                    user_invites[guild_id_str][inviter_id_str]["invited_users"].append({
                        "user_id": str(member.id),
                        "username": str(member),
                        "joined_at": datetime.now().isoformat()
                    })
                    save_invite_data()
                    
                    inviter_member = guild.get_member(inviter.id)
                    if inviter_member:
                        await assign_roles(inviter_member, invite_count)
                    
                    channel = discord.utils.get(guild.text_channels, name='general') or guild.system_channel
                    if channel:
                        await channel.send(f'Welcome {member.mention}! Invited by {inviter.mention} (Total invites: {invite_count})')
                    
                    break
    
    await update_invites(guild)

@bot.event
async def on_member_remove(member):
    guild = member.guild
    guild_id_str = str(guild.id)
    
    if guild_id_str in user_invites:
        for inviter_id, data in user_invites[guild_id_str].items():
            for invited_user in data["invited_users"]:
                if invited_user["user_id"] == str(member.id):
                    data["count"] -= 1
                    data["invited_users"].remove(invited_user)
                    save_invite_data()
                    
                    inviter_member = guild.get_member(int(inviter_id))
                    if inviter_member:
                        await assign_roles(inviter_member, data["count"])
                    
                    channel = discord.utils.get(guild.text_channels, name='general') or guild.system_channel
                    if channel:
                        await channel.send(f'{member} left the server. Invite count adjusted for <@{inviter_id}>.')
                    
                    break

@bot.command(name='invites')
async def check_invites(ctx, member: discord.Member | None = None):
    target_member = member if member is not None else ctx.author
    
    invite_count = get_user_invite_count(ctx.guild.id, target_member.id)
    
    embed = discord.Embed(
        title=f"Invite Stats for {target_member.display_name}",
        color=discord.Color.blue()
    )
    embed.add_field(name="Total Invites", value=str(invite_count), inline=False)
    
    guild_id_str = str(ctx.guild.id)
    member_id_str = str(target_member.id)
    
    if guild_id_str in user_invites and member_id_str in user_invites[guild_id_str]:
        invited_users = user_invites[guild_id_str][member_id_str]["invited_users"]
        if invited_users:
            users_list = "\n".join([f"• {u['username']}" for u in invited_users[:10]])
            if len(invited_users) > 10:
                users_list += f"\n...and {len(invited_users) - 10} more"
            embed.add_field(name="Invited Users", value=users_list, inline=False)
    
    await ctx.send(embed=embed)

@bot.command(name='leaderboard')
async def leaderboard(ctx):
    guild_id_str = str(ctx.guild.id)
    
    if guild_id_str not in user_invites or not user_invites[guild_id_str]:
        await ctx.send("No invite data available yet!")
        return
    
    sorted_users = sorted(
        user_invites[guild_id_str].items(),
        key=lambda x: x[1]["count"],
        reverse=True
    )[:10]
    
    embed = discord.Embed(
        title="Top Inviters Leaderboard",
        color=discord.Color.gold()
    )
    
    leaderboard_text = ""
    for i, (user_id, data) in enumerate(sorted_users, 1):
        member = ctx.guild.get_member(int(user_id))
        name = member.display_name if member else f"User {user_id}"
        leaderboard_text += f"{i}. {name} - **{data['count']}** invites\n"
    
    embed.description = leaderboard_text or "No data available"
    await ctx.send(embed=embed)

@bot.command(name='setroles')
@commands.has_permissions(administrator=True)
async def set_roles(ctx):
    guild = ctx.guild
    created_roles = []
    
    for threshold in ROLE_THRESHOLDS:
        role = discord.utils.get(guild.roles, name=threshold["role_name"])
        if not role:
            role = await guild.create_role(name=threshold["role_name"], mentionable=True)
            created_roles.append(threshold["role_name"])
    
    if created_roles:
        await ctx.send(f"Created roles: {', '.join(created_roles)}")
    else:
        await ctx.send("All roles already exist!")

@bot.command(name='updateall')
@commands.has_permissions(administrator=True)
async def update_all_roles(ctx):
    guild = ctx.guild
    guild_id_str = str(guild.id)
    
    if guild_id_str not in user_invites:
        await ctx.send("No invite data available!")
        return
    
    updated = 0
    for user_id, data in user_invites[guild_id_str].items():
        member = guild.get_member(int(user_id))
        if member:
            await assign_roles(member, data["count"])
            updated += 1
    
    await ctx.send(f"Updated roles for {updated} members!")

token = os.environ.get('DISCORD_BOT_TOKEN')

if not token:
    print("ERROR: DISCORD_BOT_TOKEN not found in environment variables!")
    print("Please set your Discord bot token in the Secrets.")
else:
    bot.run(token)
