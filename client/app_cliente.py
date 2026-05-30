import socket
import os
from cryptography.fernet import Fernet

def carregar_chave():
    # Tenta ler o arquivo chave.key da pasta raiz (onde você roda o comando)
    try:
        return open("chave.key", "rb").read()
    except FileNotFoundError:
        print("\n[ERRO FATAL] Arquivo 'chave.key' não encontrado!")
        print("Você precisa do arquivo de chave para rodar o cliente.\n")
        return None

def main():
    print("=======================================")
    print("    SISTEMA DE COMUNICAÇÃO SEGURA")
    print("=======================================")
    
    # 1. Escolher onde conectar
    ip_servidor = input("Digite o IP do servidor (ou aperte Enter para localhost): ")
    if ip_servidor.strip() == "":
        ip_servidor = "127.0.0.1"
        
    cliente = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        cliente.connect((ip_servidor, 5000))
    except Exception as e:
        print(f"[ERRO] Não foi possível conectar ao servidor no IP {ip_servidor}.\nDetalhes: {e}")
        return

    # 2. Área de Login
    print("\n--- AUTENTICAÇÃO ---")
    username = input("Usuário: ")
    senha = input("Senha: ")

    cliente.send(f"LOGIN|{username}|{senha}".encode('utf-8'))
    resposta_login = cliente.recv(1024).decode('utf-8')

    if not resposta_login.startswith("TOKEN|"):
        print(f"\n[FALHA] Servidor recusou a conexão: {resposta_login}")
        cliente.close()
        return

    token = resposta_login.split("|")[1]
    print(f"\n[SUCESSO] Login aprovado! Token de sessão gerado.\n")

    # Carrega a chave de criptografia após o login
    chave = carregar_chave()
    if not chave:
        cliente.close()
        return
        
    fernet = Fernet(chave)

    # 3. Menu Interativo
    while True:
        print("\n=== MENU PRINCIPAL ===")
        print("1. Enviar uma Mensagem")
        print("2. Ler Mensagens")
        print("3. Cadastrar novo usuário (Requer Admin)")
        print("4. Sair")
        opcao = input("Escolha uma opção (1-4): ")

        if opcao == "1":
            destinatario = input("\nPara quem você quer enviar? (username): ")
            mensagem = input("Digite sua mensagem: ")
            
            # Criptografa a mensagem antes de enviar
            msg_cifrada = fernet.encrypt(mensagem.encode('utf-8')).decode('utf-8')
            print(f"\n[SISTEMA] Mensagem criptografada gerada: {msg_cifrada[:30]}...")
            
            pacote = f"ENVIAR|{token}|{destinatario}|{msg_cifrada}"
            cliente.send(pacote.encode('utf-8'))
            print(f"Resposta do Servidor: {cliente.recv(1024).decode('utf-8')}")

        elif opcao == "2":
            pacote = f"LER|{token}"
            cliente.send(pacote.encode('utf-8'))
            resp = cliente.recv(4096).decode('utf-8')
            
            if resp.startswith("SUCESSO|"):
                conteudo = resp.split("SUCESSO|")[1]
                if conteudo == "Nenhuma mensagem para você.":
                    print(f"\n[CAIXA DE ENTRADA] {conteudo}")
                else:
                    mensagens = conteudo.split(" || ")
                    print("\n=== SUA CAIXA DE ENTRADA ===")
                    for m in mensagens:
                        print(m)
                    print("============================")
            else:
                print(f"\n[ERRO] {resp}")

        elif opcao == "3":
            print("\n--- ÁREA RESTRITA: CADASTRO ---")
            novo_user = input("Nome do novo usuário: ")
            nova_senha = input("Senha do novo usuário: ")
            novo_papel = input("Papel do usuário (user ou admin): ")
            
            pacote = f"CADASTRAR|{token}|{novo_user}|{nova_senha}|{novo_papel}"
            cliente.send(pacote.encode('utf-8'))
            print(f"\nResposta do Servidor: {cliente.recv(1024).decode('utf-8')}")

        elif opcao == "4":
            print("\nEncerrando conexão...")
            break
            
        else:
            print("\nOpção inválida, tente novamente.")

    cliente.close()

if __name__ == "__main__":
    main()