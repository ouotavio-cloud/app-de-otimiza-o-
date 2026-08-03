# App Facilitador

Utilitário multi-uso para Windows, com interface gráfica (tkinter) e
**zero dependências externas em runtime** — só biblioteca padrão do
Python (`tkinter`, `os`, `shutil`, `winreg`, `subprocess`).

## Funções

1. **Arquivos não usados** (`scanner.py`) — varre uma pasta e lista
   arquivos não acessados há X dias, usando `max(atime, mtime)` como
   heurística de última atividade real (atime sozinho não é confiável
   no NTFS). Ignora pastas de sistema (`Windows`, `Program Files`,
   `ProgramData`, `AppData`, `$Recycle.bin`).
2. **Exclusão permanente** (`excluir.py`) — remove arquivos/pastas com
   `os.remove`/`shutil.rmtree`, que no Windows já não passam pela
   Lixeira.
3. **Apps instalados** (`apps.py`) — lista aplicativos lendo o registro
   do Windows (`winreg`, chaves `Uninstall` em `HKLM`,
   `HKLM\WOW6432Node` e `HKCU`) e desinstala rodando o
   `UninstallString` de cada um. Fora do Windows, levanta
   `RuntimeError` de forma controlada.
4. **Arquivos duplicados** (`duplicados.py`) — agrupa arquivos por
   tamanho e, entre os que colidem, compara hash SHA-256 do conteúdo
   pra achar duplicatas exatas. Ignora as mesmas pastas de sistema do
   scanner e arquivos vazios.
5. **Otimização básica da máquina** (`otimizacao.py`) — verificações
   somente leitura: espaço livre em disco, memória RAM disponível,
   quantidade de itens de inicialização (chave `Run` do registro) e
   tamanho da pasta de temporários. Não altera nada na máquina.
6. **Agendamento por inatividade** (`agendador.py`) — monitora, em
   background (`threading.Timer` encadeado), há quanto tempo o
   mouse/teclado estão parados (`GetLastInputInfo`). Ao ultrapassar o
   limite configurado — só dentro de uma janela de horário escolhida
   pelo usuário (ex.: só das 09h às 16h) — abre o programa selecionado
   e simula um clique numa posição capturada da tela, pra selecionar a
   janela. Dispara uma vez por período de ociosidade; continua rodando
   mesmo com a janela de configuração fechada, enquanto o App
   Facilitador estiver aberto.
7. **Interface** (`gui.py`) — três abas (`ttk.Notebook`): "Arquivos não
   usados", "Arquivos duplicados" e "Apps instalados", com seleção
   múltipla e confirmação antes de qualquer exclusão/desinstalação
   irreversível; mais dois botões que abrem janelas separadas
   (`Toplevel`): "Otimização da máquina" (resultado das verificações) e
   "Agendamento" (configuração do monitor de inatividade).
   Operações demoradas rodam em thread separada; o resultado volta pra
   thread principal via `self.after(0, callback)`.

## Build

O `.exe` é compilado automaticamente pelo GitHub Actions
(`.github/workflows/build.yml`) a cada push na `main`, usando
`windows-latest` e `PyInstaller --onefile --windowed`. Não é necessário
ter Python instalado — basta baixar o artefato gerado pelo workflow.

## Testes

```
python -m unittest discover -s tests -t .
```

As partes dependentes do Windows (`apps.py`) são cobertas com um teste
que valida a falha graciosa (`RuntimeError`) fora do Windows.

## Roadmap

- [x] Localizar arquivos duplicados por hash
- [ ] Limpeza de temporários (`%TEMP%`, cache de navegador, logs antigos)
- [ ] Destaque específico pra pasta Downloads
- [ ] Gerenciador de itens de inicialização do Windows (startup)
- [ ] Relatório visual de uso de disco (maiores pastas primeiro)
- [ ] Agendamento de varredura automática com notificação
