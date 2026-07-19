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
