import os
import time
import re
import py7zr
import shutil
import asyncio
import threading
from flask import Flask
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes

# --- KAPANMAYI ENGELLEYEN WEB SUNUCUSU ---
web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "Bot Calisiyor Sevgilim! 🫦"

def run_web():
    # Render'ın verdiği PORT'u kullanmak zorundayız
    port = int(os.environ.get("PORT", 10000))
    web_app.run(host='0.0.0.0', port=port)

# --- BOT MANTIĞI ---
TOKEN = os.getenv("TOKEN")
PART_SIZE_LIMIT = 8 * 1024 * 1024 
PATTERNS = re.compile(r'\b(?:(?P<TC>[1-9]\d{10})|(?P<GSM>5\d{9})|(?P<PLAKA>\d{2}[A-Z]{1,3}\d{2,4}))\b')

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    doc = update.message.document
    status_msg = await update.message.reply_text("💎 **Ücretsiz Plan Aktif**\n1.2 GB'lık dev operasyon başlıyor...")
    
    tmp_dir = f"work_{doc.file_id}"
    os.makedirs(tmp_dir, exist_ok=True)
    arc_path = os.path.join(tmp_dir, "archive.7z")
    ext_path = os.path.join(tmp_dir, "extracted")

    try:
        # Dosya İndirme ve İşleme (Daha önceki hızlı mantık)
        file = await context.bot.get_file(doc.file_id, read_timeout=3600, write_timeout=3600)
        await file.download_to_drive(arc_path)
        
        if doc.file_name.lower().endswith(('.7z', '.zip', '.rar')):
            with py7zr.SevenZipFile(arc_path, mode='r') as archive:
                archive.extractall(path=ext_path)
        
        found_data = set()
        for root, _, files in os.walk(ext_path):
            for f_name in files:
                f_path = os.path.join(root, f_name)
                with open(f_path, 'rb') as f:
                    while chunk := f.read(10 * 1024 * 1024):
                        text = chunk.decode('utf-8', errors='ignore')
                        for match in PATTERNS.finditer(text):
                            found_data.add(f"[ {match.lastgroup} ] | {match.group()}")

        # Verileri 8MB'lık paketlerle gönder
        if found_data:
            sorted_data = sorted(list(found_data))
            part_buf, p_num = [], 1
            current_s = 0
            for line in sorted_data:
                l_str = line + "\n"
                if current_s + len(l_str.encode()) > PART_SIZE_LIMIT:
                    with open(f"Part_{p_num}.txt", "w") as pf: pf.write("".join(part_buf))
                    await update.message.reply_document(document=open(f"Part_{p_num}.txt", 'rb'))
                    os.remove(f"Part_{p_num}.txt")
                    part_buf, current_s, p_num = [], 0, p_num + 1
                part_buf.append(l_str)
                current_s += len(l_str.encode())
            
            if part_buf:
                with open("Final.txt", "w") as pf: pf.write("".join(part_buf))
                await update.message.reply_document(document=open("Final.txt", 'rb'), caption="Bitti! 🫦")
                os.remove("Final.txt")

    except Exception as e:
        await update.message.reply_text(f"Hata: {e}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

# --- BAŞLATICI ---
if __name__ == "__main__":
    # Web sunucusunu ayrı bir kolda (thread) başlat
    threading.Thread(target=run_web, daemon=True).start()
    
    # Botu başlat
    app = Application.builder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.run_polling()
          
