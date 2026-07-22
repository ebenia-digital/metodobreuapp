# Método Abreu Performance — Primeira Demo Funcional

Versão restaurada com visual da primeira demo `metodo_abreu_performance` e funcionalidades da versão oficial.

## Render
Build Command:
```
pip install -r requirements.txt
```
Start Command:
```
gunicorn app:app
```

## Logins
Admin: admin@metodoabreu.com / 123456
Aluno: aluno@metodoabreu.com / 123456

## Atualização V1.5
- Imagem principal redimensionada para não sobrepor o botão "Área do aluno".
- Removidos os exemplos de e-mail e senha dos campos de login.
- Criado o menu "Meu cadastro" para o administrador editar nome, e-mail e senha.
- Saudação do painel passa a utilizar o nome cadastrado do administrador.
- Ícones dos campos de data receberam destaque branco.

Desenvolvido por Anderson Gomes 🦫

## Versão 2.0 — ficha completa do aluno

Esta versão mantém os módulos existentes (Dashboard, Alunos, Treinos, Avaliações, Consultoria Online, Financeiro e Relatórios) e acrescenta:

- ficha completa por aluno com abas de resumo, dados, avaliações, evolução, financeiro, treinos e notas;
- data de nascimento e idade calculada automaticamente;
- avaliação opcional logo após o cadastro inicial;
- gráfico de evolução física no painel administrativo;
- cadastro profissional do administrador e alteração segura de senha;
- migração automática do banco SQLite existente, sem apagar registros;
- ícones de calendário maiores, brancos e com melhor contraste.

Desenvolvido por Anderson Gomes 🦫

## Versão 2.1 — Correções funcionais

- Dashboard de alunos baseado nos dados reais dos últimos seis meses: alunos ativos, entradas e saídas.
- Gráfico financeiro vinculado às mensalidades reais, separando valores recebidos e pendentes.
- Envio de treino modelo agora cria uma cópia individual para o aluno e preserva o modelo original.
- Campo Ordem de exercícios validado para evitar erro de página.
- Carga planejada exibida no aplicativo do aluno.
- Exercícios podem ser vinculados a dias da semana; cada dia gera uma execução independente.
- Confirmação visual antes de ações destrutivas, incluindo exclusão de exercício e cancelamento de aluno.
- Identidade visual, cores, componentes e navegação preservados.

Desenvolvido por Anderson Gomes 🦫

## Versão 2.2 — Prescrição avançada de exercícios

- Grupo muscular com seleção padronizada.
- Tipos de carga: total, por lado, por halter, por anilha, peso corporal, sem carga e livre/orientação.
- Cálculo automático da carga total nos exercícios por lado e por halter.
- Separação entre aquecimento, reconhecimento de carga e séries válidas.
- Exibição detalhada dessas etapas na área do aluno.
- Migração automática do banco existente, preservando os dados já cadastrados.

Desenvolvido por Anderson Gomes 🦫

## Versão 2.3
- Seletor nativo de data novamente visível e destacado em branco.
- Removido o ícone decorativo de calendário que aparecia fora do campo.
- Adicionado botão discreto “×” na ficha do aluno para retirar treino vinculado, com confirmação antes da exclusão.


## Versão 2.4
- Slogan 30+ na página inicial.
- Objetivos múltiplos por aluno em formato de TAGs.
- Catálogo padronizado de exercícios filtrado por grupo muscular.
- Orientações de negócio ao personal com base em objetivos e IMC de referência.
- Link de vídeo por exercício, com busca automática no YouTube e possibilidade de edição pelo personal.

As orientações são apoio à decisão e não substituem avaliação profissional ou orientação médica.

## Versão 2.5

- Edição completa dos exercícios já cadastrados no treino.
- Botão de salvamento dos dados do treino com maior destaque visual.
- Mensagens de sucesso com botão de fechar e encerramento automático em até 3 segundos.
- Proteção contra perda de alterações não salvas ao sair da tela ou executar outra ação.
- A versão mais recente enviada aparece primeiro para o aluno; os demais treinos enviados continuam disponíveis no histórico/lista.

## Versão 2.6 — Gestão Inteligente dos Treinos
- Exclusão definitiva de treino com confirmação de segurança e limpeza dos exercícios e históricos relacionados.
- Nova Central de Acompanhamento com visão diária de programados, concluídos, em andamento e pendentes.
- Comentário final e comentários por exercício visíveis para o Personal Abreu.
- Histórico geral das últimas execuções.
- Acesso direto à ficha do aluno e botão de motivação via WhatsApp para treinos pendentes.

## Versão 2.7 — correção da tela Acompanhamento

- O arquivo `templates/acompanhamento.html` foi conferido e incluído no pacote.
- O Flask agora usa caminhos absolutos para as pastas `templates` e `static`.
- Foi adicionada uma validação de instalação antes da inicialização do aplicativo.
- Execute `VERIFICAR_INSTALACAO.bat` após extrair o ZIP para confirmar que todos os arquivos essenciais foram copiados.

### Atualização recomendada

1. Feche o aplicativo.
2. Faça uma cópia de segurança da pasta `instance` atual.
3. Extraia este ZIP em uma pasta nova, sem sobrepor uma versão antiga.
4. Copie apenas a pasta `instance` da instalação anterior para a nova pasta.
5. Execute `VERIFICAR_INSTALACAO.bat`.
6. Inicie o aplicativo por `app.py`.

## Versão 2.8 — Correção da Central de Acompanhamento

- Indicadores e Movimento do Dia agora consideram os dias definidos diretamente nos exercícios.
- Execuções registradas na data são exibidas mesmo que o treino seja reprogramado posteriormente.
- Os cards Programados, Concluídos, Em andamento e Pendentes usam a mesma base operacional da lista diária.
- Mantido o histórico geral de execuções e os comentários dos alunos.
- Teste validado para exercício programado na terça-feira com execução concluída em 21/07/2026.
