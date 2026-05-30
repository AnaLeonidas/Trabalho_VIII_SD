import sqlite3
import hashlib
import os

def criar_banco():
    # Garante que estamos criando o arquivo dentro da pasta server/
    caminho_bd = os.path.join(os.path.dirname(__file__), 'sistema.db')
    
    conn = sqlite3.connect(caminho_bd)
    cursor = conn.cursor()

    # 1. Criando a tabela de usuários
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            senha_hash TEXT NOT NULL,
            papel TEXT NOT NULL
        )
    ''')

    # 2. Criando a tabela de mensagens (conforme exigido no PDF)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mensagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            remetente TEXT NOT NULL,
            destinatario TEXT NOT NULL,
            conteudo_cifrado BLOB NOT NULL,
            timestamp TEXT NOT NULL,
            lida INTEGER DEFAULT 0
        )
    ''')

    # 3. Criando o usuário Admin padrão
    # O trabalho pede regras diferentes para papel: user e papel: admin
    senha_admin = 'admin123'
    senha_admin_hash = hashlib.sha256(senha_admin.encode('utf-8')).hexdigest()
    
    # O comando INSERT OR IGNORE evita erros se você rodar este arquivo mais de uma vez
    cursor.execute('''
        INSERT OR IGNORE INTO usuarios (username, senha_hash, papel) 
        VALUES ('admin', ?, 'admin')
    ''', (senha_admin_hash,))

    conn.commit()
    conn.close()
    print("[BANCO DE DADOS] Arquivo 'sistema.db' criado e tabelas configuradas com sucesso!")

if __name__ == '__main__':
    criar_banco()