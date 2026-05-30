import socket
import threading
import sqlite3
import hashlib
import secrets
import os
import datetime
from cryptography.fernet import Fernet

HOST = '0.0.0.0'
PORT = 5000

sessoes_ativas = {}

def conectar_banco():
    caminho_bd = os.path.join(os.path.dirname(__file__), 'sistema.db')
    return sqlite3.connect(caminho_bd)

def processar_comando(dados, addr):
    partes = dados.split('|')
    comando = partes[0]

    if comando == 'LOGIN':
        if len(partes) != 3:
            return "ERRO|Formato invalido."
        username, senha = partes[1], partes[2]
        senha_hash = hashlib.sha256(senha.encode('utf-8')).hexdigest()

        conn = conectar_banco()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM usuarios WHERE username = ? AND senha_hash = ?", (username, senha_hash))
        resultado = cursor.fetchone()
        conn.close()

        if resultado:
            token = secrets.token_hex(16)
            sessoes_ativas[token] = username
            print(f"[LOGIN] {username} autenticado.")
            return f"TOKEN|{token}"
        return "ERRO|Credenciais invalidas"

    elif comando == 'ENVIAR':
        if len(partes) != 4:
            return "ERRO|Formato invalido."
        token, destinatario, conteudo_cifrado_str = partes[1], partes[2], partes[3]

        if token not in sessoes_ativas:
            return "ERRO|Token invalido."
            
        remetente = sessoes_ativas[token]
        timestamp = datetime.datetime.now().isoformat()
        conteudo_cifrado_bytes = conteudo_cifrado_str.encode('utf-8')

        conn = conectar_banco()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO mensagens (remetente, destinatario, conteudo_cifrado, timestamp, lida)
            VALUES (?, ?, ?, ?, ?)
        ''', (remetente, destinatario, conteudo_cifrado_bytes, timestamp, 0))
        conn.commit()
        conn.close()
        
        print(f"[MENSAGEM] {remetente} enviou para {destinatario}.")
        return "SUCESSO|Mensagem enviada."

    elif comando == 'LER':
        if len(partes) != 2:
            return "ERRO|Formato invalido."
        token = partes[1]

        if token not in sessoes_ativas:
            return "ERRO|Token invalido."

        usuario_logado = sessoes_ativas[token]

        conn = conectar_banco()
        cursor = conn.cursor()
        cursor.execute("SELECT papel FROM usuarios WHERE username = ?", (usuario_logado,))
        papel = cursor.fetchone()[0]

        if papel == 'admin':
            cursor.execute("SELECT id, remetente, destinatario, conteudo_cifrado, timestamp FROM mensagens")
        else:
            cursor.execute("SELECT id, remetente, destinatario, conteudo_cifrado, timestamp FROM mensagens WHERE destinatario = ?", (usuario_logado,))

        mensagens = cursor.fetchall()
        
        if not mensagens:
            conn.close()
            return "SUCESSO|Nenhuma mensagem para você."

        try:
            chave = open("chave.key", "rb").read()
            fernet = Fernet(chave)
        except FileNotFoundError:
            conn.close()
            return "ERRO|Chave de criptografia não encontrada."

        linhas_resposta = []
        for msg in mensagens:
            msg_id, remetente, dest, conteudo_cifrado_bytes, timestamp = msg
            try:
                conteudo_claro = fernet.decrypt(conteudo_cifrado_bytes).decode('utf-8')
                linhas_resposta.append(f"[{timestamp[:16]}] De {remetente} para {dest}: {conteudo_claro}")
                cursor.execute("UPDATE mensagens SET lida = 1 WHERE id = ?", (msg_id,))
            except Exception:
                linhas_resposta.append(f"[{timestamp[:16]}] De {remetente} para {dest}: [ERRO AO DESCRIPTOGRAFAR]")

        conn.commit()
        conn.close()
        texto_final = " || ".join(linhas_resposta)
        return f"SUCESSO|{texto_final}"

    # --- NOVAS LÓGICAS DO ADMINISTRADOR ---
    elif comando == 'CADASTRAR':
        if len(partes) != 5:
            return "ERRO|Formato invalido."
        
        token, novo_user, nova_senha, novo_papel = partes[1], partes[2], partes[3], partes[4]

        if token not in sessoes_ativas:
            return "ERRO|Token invalido."
            
        usuario_logado = sessoes_ativas[token]
        
        conn = conectar_banco()
        cursor = conn.cursor()
        cursor.execute("SELECT papel FROM usuarios WHERE username = ?", (usuario_logado,))
        papel_logado = cursor.fetchone()[0]

        if papel_logado != 'admin':
            conn.close()
            return "ERRO|Acesso negado. Apenas admins podem cadastrar usuarios."

        nova_senha_hash = hashlib.sha256(nova_senha.encode('utf-8')).hexdigest()
        
        try:
            cursor.execute("INSERT INTO usuarios (username, senha_hash, papel) VALUES (?, ?, ?)", (novo_user, nova_senha_hash, novo_papel))
            conn.commit()
            resultado = "SUCESSO|Usuario cadastrado com sucesso."
        except sqlite3.IntegrityError:
            resultado = "ERRO|Usuario ja existe no sistema."
        finally:
            conn.close()
            
        return resultado
        
    elif comando == 'LISTAR':
        if len(partes) != 2:
            return "ERRO|Formato invalido."
        
        token = partes[1]
        
        if token not in sessoes_ativas:
            return "ERRO|Token invalido."
            
        usuario_logado = sessoes_ativas[token]
        
        conn = conectar_banco()
        cursor = conn.cursor()
        cursor.execute("SELECT papel FROM usuarios WHERE username = ?", (usuario_logado,))
        papel_logado = cursor.fetchone()[0]
        
        if papel_logado != 'admin':
            conn.close()
            return "ERRO|Acesso negado."
            
        cursor.execute("SELECT username, papel FROM usuarios")
        usuarios = cursor.fetchall()
        conn.close()
        
        lista_str = " || ".join([f"{u[0]} ({u[1]})" for u in usuarios])
        return f"SUCESSO|{lista_str}"

    return "ERRO|Comando desconhecido."

def handle_client(conn, addr):
    try:
        while True:
            dados = conn.recv(4096).decode('utf-8')
            if not dados:
                break 
            resposta = processar_comando(dados, addr)
            conn.send(resposta.encode('utf-8'))
    except Exception:
        pass
    finally:
        conn.close()

def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    print(f"[INICIADO] Servidor TCP escutando em {HOST}:{PORT}...")
    try:
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle_client, args=(conn, addr)).start()
    except KeyboardInterrupt:
        print("\n[ENCERRANDO] Servidor desligado.")
    finally:
        server.close()

if __name__ == "__main__":
    start_server()