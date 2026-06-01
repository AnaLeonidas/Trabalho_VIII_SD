# Sistema de Comunicação Segura entre Processos Distribuídos

Trabalho 08 — Sistemas Distribuídos  
Sistema de troca de mensagens entre processos com autenticação, criptografia e controle de acesso.

---

## Descrição

O sistema é composto por um **servidor central** e **clientes** que se comunicam via sockets TCP. Apenas usuários autenticados podem enviar e receber mensagens, que trafegam sempre criptografadas pela rede.

### Arquitetura de Segurança

**Autenticação**  
- Senhas armazenadas como hash SHA-256 (nunca em texto claro).  
- Após login bem-sucedido, o servidor gera um token de sessão aleatório (`secrets.token_hex`) e o devolve ao cliente.  
- Todas as requisições seguintes exigem esse token — sem ele, o servidor rejeita o comando.  
- O token é removido do servidor assim que o cliente se desconecta.

**Criptografia**  
- Mensagens criptografadas com **Fernet** (criptografia simétrica AES-128-CBC + HMAC), da biblioteca `cryptography`.  
- A chave (`chave.key`) é compartilhada entre cliente e servidor.  
- O servidor armazena as mensagens cifradas no banco e descriptografa apenas na entrega ao destinatário.

**Controle de Acesso**  

| Ação                        | `user` | `admin` |
|-----------------------------|--------|---------|
| Enviar mensagem             | ✅     | ✅      |
| Ler suas próprias mensagens | ✅     | ✅      |
| Ler mensagens de outros     | ❌     | ✅      |
| Cadastrar novo usuário      | ❌     | ✅      |
| Ver usuários ativos         | ❌     | ✅      |

**Armazenamento**  
- Banco de dados SQLite (`sistema.db`) com mensagens persistidas entre sessões.  
- Campos: `id`, `remetente`, `destinatario`, `conteudo_cifrado`, `timestamp`, `lida`.

---

## Estrutura do Projeto

```
Trab08/
├── server/
│   ├── server.py        # Servidor TCP central
│   ├── database.py      # Criação e inicialização do banco SQLite
│   └── sistema.db       # Banco de dados (gerado automaticamente)
├── client/
│   ├── app_cliente.py   # Cliente interativo
│   └── chave.key        # Chave de criptografia compartilhada
├── requirements.txt
└── README.md
```

---

## Instalação

> Requer Python 3.8 ou superior.

```bash
pip install -r requirements.txt
```

---

## Como Executar

### 1. Inicializar o banco de dados (apenas na primeira vez)

Dentro da pasta `server/`:

```bash
cd server
python database.py
```

### 2. Iniciar o servidor

Dentro da pasta `server/`:

```bash
python server.py
```

O servidor ficará escutando na porta **5000**.

### 3. Iniciar o cliente

Em outro terminal, dentro da pasta `client/`:

```bash
cd client
python app_cliente.py
```

Quando solicitado, informe o IP do servidor:
- **Mesma máquina:** pressione Enter (usa `127.0.0.1` automaticamente).
- **Outra máquina na rede:** digite o IP local do servidor (ex: `192.168.1.10`).

### 4. Fazer login

Use um dos usuários pré-cadastrados no banco ou peça ao admin para cadastrar um novo.

---

## Usuários padrão (exemplo)

| Username | Senha    | Papel |
|----------|----------|-------|
| admin    | admin123 | admin |
| gabriel    | lima123 | admin  |
| elder      | elder123   | user  |

### 5. Prints

![Screenshot 1](./prints/screenshot1.png)
![Screenshot 2](./prints/screenshot2.png)
![Screenshot 3](./prints/screenshot3.png)
![Screenshot 4](./prints/screenshot4.png)