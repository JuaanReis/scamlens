# CLI administrativa

O módulo `api.cli.admin` fornece um console interativo para administrar uma instância ScamLens pela API HTTP. A URL padrão é `https://phishware-production-5613736e.up.railway.app`.
O menu usa Questionary: cada opção apresenta o método HTTP e o caminho da rota. Navegue pelas rotas com as setas e pressione Enter para abrir os filtros ou parâmetros daquela operação.

## Iniciar

Instale o projeto no ambiente Python e execute o comando:

```powershell
python -m pip install -e .
python -m pip install questionary
python -m api.cli.admin
```

O CLI pede e-mail e senha pelo terminal; a senha é mascarada. O login usa `POST /api/auth/login`. Em seguida, `GET /api/admin/health/version` confirma que a conta realmente tem permissão de admin. Use uma conta que já seja admin; o CLI não altera permissões nem contorna a autenticação do servidor.

Para selecionar outra instância:

```powershell
python -m api.cli.admin --base-url https://seu-servidor
```

Ou defina `SCAMLENS_API_URL`. A opção `--timeout` altera o tempo limite HTTP em segundos. O programa valida TLS normalmente, mantém cookies apenas na memória durante a sessão e chama `POST /api/auth/logout` ao sair.

## Operações do menu

| Menu | Rotas usadas |
| --- | --- |
| Métricas | `GET /api/admin/metrics` |
| Usuários e planos | `GET /api/admin/users`, `PATCH /api/admin/users/{user_id}/active`, `PATCH /api/admin/users/{user_id}/plan` |
| Scans e detalhes | `GET /api/admin/scans`, `GET /api/scurl/scans/{identifier}`, `GET /api/scfs/scans/{scan_id}`, `GET /api/scpix/scans/{scan_id}` |
| Logs de requisição | `GET /api/admin/request-logs` |
| Arquivos de log | `GET /api/admin/logs`, `GET /api/admin/logs/{filename:path}` |
| Chat e moderação | `GET /api/chat/messages`, `DELETE /api/chat/messages/{message_id}`, `GET/POST/DELETE /api/chat/blocked-words` |
| Health e versão | `GET /health`, `GET /api/admin/health/version` |
| Sessão | `POST /api/auth/login`, `POST /api/auth/refresh` quando necessário, `POST /api/auth/logout` |

Alterações de usuário, exclusão de mensagens e mudanças na lista de termos bloqueados pedem confirmação no terminal. Leituras administrativas são registradas pelo backend em `admin_audit_log`. Os filtros de módulo e nível disponíveis para logs seguem os valores aceitos pela API. O módulo `scimg` não tem histórico de scans nem filtro correspondente nos logs do banco.

O catálogo de rotas administrativas também pode ser aberto pelo item **Catálogo de rotas** no menu.
