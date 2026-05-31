import socket
import os
from cryptography.fernet import Fernet

def carregar_chave():
    try:
        return open("chave.key", "rb").read()
    except FileNotFoundError:
        print("\n[ERRO] Arquivo 'chave.key' não encontrado!")
        print("Você precisa do arquivo de chave para rodar o cliente.\n")
        return None

def conectar(ip_servidor):
    cliente = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    cliente.connect((ip_servidor, 5000))
    return cliente

def fazer_login(cliente):
    print("\n--- Autenticação ---")
    username = input("Usuário: ")
    senha = input("Senha: ")

    cliente.send(f"LOGIN|{username}|{senha}".encode('utf-8'))
    resposta = cliente.recv(1024).decode('utf-8')

    if not resposta.startswith("TOKEN|"):
        print(f"\n[FALHA] Servidor recusou a conexão: {resposta}")
        return None, None

    partes = resposta.split("|")
    token = partes[1]
    papel = partes[2] if len(partes) > 2 else "user"
    print(f"\n[SUCESSO] Login aprovado! Conectado como '{papel}'.\n")
    return token, papel

def menu_principal(cliente, token, papel, fernet):

    eh_admin = (papel == "admin")

    while True:
        print("\n--- MENU PRINCIPAL ---")
        print("1. Enviar uma Mensagem")
        print("2. Ler Mensagens")
        print(f"3. Cadastrar novo usuário {'(Admin)' if eh_admin else '[RESTRITO]'}")
        print(f"4. Listar usuários ativos  {'(Admin)' if eh_admin else '[RESTRITO]'}")
        print("5. Sair / Trocar de usuário")
        print("6. Encerrar programa")
        opcao = input("Escolha uma opção (1-6): ")

        if opcao == "1":
            destinatario = input("\nPara quem você quer enviar? (username): ")
            mensagem = input("Digite sua mensagem: ")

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
                    print("\n--- Caixa de entrada ---")
                    for m in mensagens:
                        print(m)
                    print("-----------------------")
            else:
                print(f"\n[ERRO] {resp}")

        elif opcao == "3":
            if not eh_admin:
                print("\n[ACESSO NEGADO] Apenas administradores podem cadastrar usuários.")
                continue

            print("\n--- Cadastro ---")
            novo_user = input("Nome do novo usuário: ")
            nova_senha = input("Senha do novo usuário: ")
            novo_papel = input("Papel do usuário (user ou admin): ")

            pacote = f"CADASTRAR|{token}|{novo_user}|{nova_senha}|{novo_papel}"
            cliente.send(pacote.encode('utf-8'))
            print(f"\nResposta do Servidor: {cliente.recv(1024).decode('utf-8')}")

        elif opcao == "4":
            if not eh_admin:
                print("\n[ACESSO NEGADO] Apenas administradores podem listar usuários")
                continue

            pacote = f"LISTAR|{token}"
            cliente.send(pacote.encode('utf-8'))
            resp = cliente.recv(4096).decode('utf-8')

            if resp.startswith("SUCESSO|"):
                usuarios = resp.split("SUCESSO|")[1].split(" || ")
                print("\n---    Usuários ativos ---")
                for u in usuarios:
                    print(f"  • {u}")
                print("------------------------")
            else:
                print(f"\n[ERRO] {resp}")

        elif opcao == "5":
            print("\nFazendo logout... Voltando à tela de login")
            return True   

        elif opcao == "6":
            print("\nEncerrando programa...")
            return False 

        else:
            print("\nOpção inválida, tente novamente.")

def main():
    print("Trabalho 8")


    chave = carregar_chave()
    if not chave:
        return
    fernet = Fernet(chave)

    ip_servidor = input("Digite o IP do servidor (Enter = 127.0.0.1): ").strip()
    if ip_servidor == "":
        ip_servidor = "127.0.0.1"

    while True:
        try:
            cliente = conectar(ip_servidor)
        except Exception as e:
            print(f"\n[ERRO] Não foi possível conectar ao servidor em {ip_servidor}.\nDetalhes: {e}")
            return

        token, papel = fazer_login(cliente)

        if token is None:
            tentativa = input("\nDeseja tentar novamente? (s/n): ").strip().lower()
            cliente.close()
            if tentativa != 's':
                print("Encerrando.")
                break
            continue

        continuar = menu_principal(cliente, token, papel, fernet)
        cliente.close()

        if not continuar:
            break

if __name__ == "__main__":
    main()
