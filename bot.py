import os
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ================= SETTINGS =================

BOT_TOKEN = os.getenv("BOT_TOKEN")

ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

CHANNEL = os.getenv("CHANNEL", "@easyincome_x_support")

REFERRAL_BONUS = 5
MIN_WITHDRAW = 50

# ================= DATABASE =================

conn = sqlite3.connect("bot.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    balance REAL DEFAULT 0,
    referrer INTEGER,
    joined INTEGER DEFAULT 0
)
""")

conn.commit()


def get_user(user_id):
    cursor.execute(
        "SELECT user_id, balance, referrer, joined FROM users WHERE user_id=?",
        (user_id,)
    )
    return cursor.fetchone()


def create_user(user_id, referrer=None):
    if not get_user(user_id):
        cursor.execute(
            "INSERT INTO users (user_id, balance, referrer, joined) VALUES (?, 0, ?, 0)",
            (user_id, referrer)
        )
        conn.commit()


def get_balance(user_id):
    user = get_user(user_id)
    return user[1] if user else 0


# ================= START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user = update.effective_user
    user_id = user.id

    referrer = None

    if context.args:
        try:
            referrer = int(context.args[0])

            if referrer == user_id:
                referrer = None

        except ValueError:
            referrer = None

    create_user(user_id, referrer)

    keyboard = [
        [
            InlineKeyboardButton(
                "📢 Join Channel",
                url=f"https://t.me/{CHANNEL.replace('@', '')}"
            )
        ],
        [
            InlineKeyboardButton(
                "✅ Check Join",
                callback_data="check_join"
            )
        ]
    ]

    await update.message.reply_text(
        "👋 Welcome to Easy Income Referral!\n\n"
        "💰 Earn money by referring your friends.\n\n"
        "🔐 আগে আমাদের Channel-এ Join করুন।\n"
        "তারপর নিচের ✅ Check Join বাটনে চাপ দিন।",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ================= CHECK JOIN =================

async def check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    try:
        member = await context.bot.get_chat_member(
            CHANNEL,
            user_id
        )

        if member.status in ["member", "administrator", "creator"]:

            user = get_user(user_id)

            if user and user[3] == 0:

                cursor.execute(
                    "UPDATE users SET joined=1 WHERE user_id=?",
                    (user_id,)
                )
                conn.commit()

                # Referral bonus
                if user[2]:

                    referrer_id = user[2]

                    cursor.execute(
                        "UPDATE users SET balance = balance + ? WHERE user_id=?",
                        (REFERRAL_BONUS, referrer_id)
                    )

                    conn.commit()

                    try:
                        await context.bot.send_message(
                            referrer_id,
                            f"🎉 আপনার referral থেকে একজন নতুন user join করেছে!\n\n"
                            f"💰 Bonus: {REFERRAL_BONUS} টাকা"
                        )
                    except:
                        pass

            keyboard = [
                [
                    InlineKeyboardButton(
                        "👤 My Account",
                        callback_data="account"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🔗 Referral Link",
                        callback_data="referral"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "💸 Withdraw",
                        callback_data="withdraw"
                    )
                ]
            ]

            await query.edit_message_text(
                "✅ Channel Join Verified!\n\n"
                "🎉 আপনার account active হয়েছে।",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

        else:

            await query.edit_message_text(
                "❌ আপনি এখনও Channel-এ Join করেননি।\n\n"
                "আগে Join করুন, তারপর আবার Check Join চাপুন।",
                reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton(
                            "📢 Join Channel",
                            url=f"https://t.me/{CHANNEL.replace('@', '')}"
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            "🔄 Check Join",
                            callback_data="check_join"
                        )
                    ]
                ])
            )

    except Exception as e:

        await query.edit_message_text(
            "⚠️ Channel check করা যাচ্ছে না।\n\n"
            "Bot-কে Channel-এর Administrator করে আবার চেষ্টা করুন।"
        )


# ================= ACCOUNT =================

async def account(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    balance = get_balance(user_id)

    await query.edit_message_text(
        f"👤 My Account\n\n"
        f"🆔 User ID: `{user_id}`\n"
        f"💰 Balance: {balance:.2f} টাকা",
        parse_mode="Markdown"
    )


# ================= REFERRAL =================

async def referral(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    bot = await context.bot.get_me()

    link = f"https://t.me/{bot.username}?start={user_id}"

    await query.edit_message_text(
        f"🔗 আপনার Referral Link:\n\n"
        f"{link}\n\n"
        f"👥 এই Link দিয়ে কেউ Join করলে আপনি পাবেন "
        f"💰 {REFERRAL_BONUS} টাকা।"
    )


# ================= WITHDRAW =================

async def withdraw(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    balance = get_balance(user_id)

    if balance < MIN_WITHDRAW:

        await query.edit_message_text(
            f"❌ আপনার Balance যথেষ্ট নয়।\n\n"
            f"💰 বর্তমান Balance: {balance:.2f} টাকা\n"
            f"💸 Minimum Withdraw: {MIN_WITHDRAW} টাকা"
        )

        return

    context.user_data["withdraw"] = True

    await query.edit_message_text(
        f"💸 Withdraw Request\n\n"
        f"আপনার Balance: {balance:.2f} টাকা\n\n"
        f"আপনি কত টাকা Withdraw করতে চান লিখুন।\n\n"
        f"Minimum: {MIN_WITHDRAW} টাকা"
    )


# ================= WITHDRAW MESSAGE =================

async def withdraw_message(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not context.user_data.get("withdraw"):
        return

    user_id = update.effective_user.id

    try:
        amount = float(update.message.text)

    except ValueError:

        await update.message.reply_text(
            "❌ সঠিক Amount লিখুন। যেমন: 50"
        )
        return

    balance = get_balance(user_id)

    if amount < MIN_WITHDRAW:

        await update.message.reply_text(
            f"❌ Minimum Withdraw {MIN_WITHDRAW} টাকা।"
        )
        return

    if amount > balance:

        await update.message.reply_text(
            "❌ আপনার Balance-এর চেয়ে বেশি Withdraw করতে পারবেন না।"
        )
        return

    context.user_data["withdraw_amount"] = amount
    context.user_data["withdraw"] = False
    context.user_data["payment"] = True

    await update.message.reply_text(
        "💳 এখন আপনার Payment Number লিখুন।\n\n"
        "যেমন: bKash / Nagad Number"
    )


# ================= PAYMENT =================

async def payment_message(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not context.user_data.get("payment"):
        return

    user_id = update.effective_user.id
    payment = update.message.text
    amount = context.user_data.get("withdraw_amount")

    context.user_data["payment"] = False

    # Deduct balance
    cursor.execute(
        "UPDATE users SET balance = balance - ? WHERE user_id=?",
        (amount, user_id)
    )

    conn.commit()

    await update.message.reply_text(
        "✅ Withdraw Request Submitted!\n\n"
        f"💰 Amount: {amount:.2f} টাকা\n"
        f"💳 Payment: {payment}\n\n"
        "⏳ Admin আপনার request check করে payment করবে।"
    )

    # Admin notification
    try:

        await context.bot.send_message(
            ADMIN_ID,
            f"🔔 NEW WITHDRAW REQUEST\n\n"
            f"👤 User ID: {user_id}\n"
            f"💰 Amount: {amount:.2f} টাকা\n"
            f"💳 Payment: {payment}"
        )

    except:
        pass


# ================= COMMANDS =================

async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = update.effective_user.id
    balance = get_balance(user_id)

    await update.message.reply_text(
        f"💰 আপনার Balance: {balance:.2f} টাকা"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.message.reply_text(
        "📚 Commands\n\n"
        "/start - Start Bot\n"
        "/balance - Check Balance\n"
        "/withdraw - Withdraw Money\n"
        "/help - Help"
    )


# ================= MAIN =================

def main():

    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable is missing!")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("balance", balance_command))
    app.add_handler(CommandHandler("withdraw", withdraw))
    app.add_handler(CommandHandler("help", help_command))

    app.add_handler(
        CallbackQueryHandler(check_join, pattern="check_join")
    )

    app.add_handler(
        CallbackQueryHandler(account, pattern="account")
    )

    app.add_handler(
        CallbackQueryHandler(referral, pattern="referral")
    )

    app.add_handler(
        CallbackQueryHandler(withdraw, pattern="withdraw")
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            withdraw_message
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            payment_message
        )
    )

    print("Easy Income Referral Bot is running...")

    app.run_polling()


if __name__ == "__main__":
    main()
