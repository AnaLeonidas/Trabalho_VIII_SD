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
sessoes_lock = threading.Lock()

def conectar_banco():
    caminho_bd = os.path.join(os.path.dirname(__file__), 'sistema.db')
    return sqlite3.connect(caminho_bd)

def processar_comando(dados, addr, token_da_conexao):

    partes = dados.split('|')
    comando = partes[0]

    if comando == 'LOGIN':
        if len(partes) != 3:
            return "ERRO|Formato invalido.", token_da_conexao
        username, senha = partes[1], partes[2]
        senha_hash = hashlib.sha256(senha.encode('utf-8')).hexdigest()

        conn = conectar_banco()
        cursor = conn.cursor()
        cursor.execute("SELECT papel FROM usuarios WHERE username = ? AND senha_hash = ?", (username, senha_hash))
        resultado = cursor.fetchone()
        conn.close()

        if resultado:
            papel = resultado[0]
            token = secrets.token_hex(16)
            with sessoes_lock:
                sessoes_ativas[token] = (username, papel)
            print(f"[LOGIN] {username} autenticado como '{papel}' ({addr[0]}).")
            return f"TOKEN|{token}|{papel}", token
        return "ERRO|Credenciais invalidas", None

    elif comando == 'ENVIAR':
        if len(partes) != 4:
            return "ERRO|Formato invalido.", token_da_conexao
        token, destinatario, conteudo_cifrado_str = partes[1], partes[2], partes[3]

        with sessoes_lock:
            sessao = sessoes_ativas.get(token)
        if not sessao:
            return "ERRO|Token invalido.", token_da_conexao

        remetente, _ = sessao
        timestamp = datetime.datetime.now().isoformat()

        conn = conectar_banco()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO mensagens (remetente, destinatario, conteudo_cifrado, timestamp, lida)
            VALUES (?, ?, ?, ?, ?)
        ''', (remetente, destinatario, conteudo_cifrado_str.encode('utf-8'), timestamp, 0))
        conn.commit()
        conn.close()

        print(f"[MENSAGEM] {remetente} -> {destinatario}")
        return "SUCESSO|Mensagem enviada.", token_da_conexao

    elif comando == 'LER':
        if len(partes) != 2:
            return "ERRO|Formato invalido.", token_da_conexao
        token = partes[1]

        with sessoes_lock:
            sessao = sessoes_ativas.get(token)
        if not sessao:
            return "ERRO|Token invalido.", token_da_conexao

        usuario_logado, papel = sessao

        conn = conectar_banco()
        cursor = conn.cursor()

        if papel == 'admin':
            cursor.execute("SELECT id, remetente, destinatario, conteudo_cifrado, timestamp FROM mensagens")
        else:
            cursor.execute(
                "SELECT id, remetente, destinatario, conteudo_cifrado, timestamp FROM mensagens WHERE destinatario = ?",
                (usuario_logado,)
            )

        mensagens = cursor.fetchall()

        if not mensagens:
            conn.close()
            return "SUCESSO|Nenhuma mensagem para você.", token_da_conexao

        try:
            chave = open("chave.key", "rb").read()
            fernet = Fernet(chave)
        except FileNotFoundError:
            conn.close()
            return "ERRO|Chave de criptografia não encontrada.", token_da_conexao

        linhas = []
        for msg_id, remetente, dest, conteudo_bytes, timestamp in mensagens:
            try:
                texto = fernet.decrypt(conteudo_bytes).decode('utf-8')
                linhas.append(f"[{timestamp[:16]}] De {remetente} para {dest}: {texto}")
                cursor.execute("UPDATE mensagens SET lida = 1 WHERE id = ?", (msg_id,))
            except Exception:
                linhas.append(f"[{timestamp[:16]}] De {remetente} para {dest}: [ERRO AO DESCRIPTOGRAFAR]")

        conn.commit()
        conn.close()
        return f"SUCESSO|{' || '.join(linhas)}", token_da_conexao

    elif comando == 'CADASTRAR':
        if len(partes) != 5:
            return "ERRO|Formato invalido.", token_da_conexao

        token, novo_user, nova_senha, novo_papel = partes[1], partes[2], partes[3], partes[4]

        with sessoes_lock:
            sessao = sessoes_ativas.get(token)
        if not sessao:
            return "ERRO|Token invalido.", token_da_conexao

        _, papel_logado = sessao
        if papel_logado != 'admin':
            return "ERRO|Acesso negado. Apenas admins podem cadastrar usuarios.", token_da_conexao

        nova_senha_hash = hashlib.sha256(nova_senha.encode('utf-8')).hexdigest()
        conn = conectar_banco()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO usuarios (username, senha_hash, papel) VALUES (?, ?, ?)",
                (novo_user, nova_senha_hash, novo_papel)
            )
            conn.commit()
            resultado = "SUCESSO|Usuario cadastrado com sucesso."
        except sqlite3.IntegrityError:
            resultado = "ERRO|Usuario ja existe no sistema."
        finally:
            conn.close()
        return resultado, token_da_conexao

    elif comando == 'LISTAR':
        if len(partes) != 2:
            return "ERRO|Formato invalido.", token_da_conexao

        token = partes[1]

        with sessoes_lock:
            sessao = sessoes_ativas.get(token)
        if not sessao:
            return "ERRO|Token invalido.", token_da_conexao

        _, papel_logado = sessao
        if papel_logado != 'admin':
            return "ERRO|Acesso negado.", token_da_conexao

        with sessoes_lock:
            usuarios_ativos = {username: papel for username, papel in sessoes_ativas.values()}

        if not usuarios_ativos:
            return "SUCESSO|Nenhum usuário ativo no momento.", token_da_conexao

        lista_str = " || ".join([f"{u} ({p})" for u, p in sorted(usuarios_ativos.items())])
        return f"SUCESSO|{lista_str}", token_da_conexao

    return "ERRO|Comando desconhecido.", token_da_conexao


def handle_client(conn, addr):
    token_atual = None
    try:
        while True:
            dados = conn.recv(4096).decode('utf-8')
            if not dados:
                break
            resposta, token_atual = processar_comando(dados, addr, token_atual)
            conn.send(resposta.encode('utf-8'))
    except Exception:
        pass
    finally:
        if token_atual:
            with sessoes_lock:
                username = sessoes_ativas.pop(token_atual, (None,))[0]
            if username:
                print(f"[DESCONECTADO] {username} ({addr[0]}) saiu.")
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
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        print("\n[ENCERRANDO] Servidor desligado.")
    finally:
        server.close()

if __name__ == "__main__":
    start_server()
