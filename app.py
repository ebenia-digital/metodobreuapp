import os
import sqlite3
from datetime import datetime, date, timedelta
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, session, flash, g

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'metodo-abreu-dev-key')
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['DATABASE'] = os.path.join(BASE_DIR, 'instance', 'metodo_abreu.db')
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static', 'uploads', 'comprovantes')
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'webp'}
WHATSAPP_LINK = 'https://wa.me/5521975141125?text=Ol%C3%A1%20Abreu!%20Conheci%20o%20M%C3%A9todo%20Abreu%20Performance%20e%20gostaria%20de%20saber%20mais%20sobre%20os%20treinos.'

os.makedirs(os.path.dirname(app.config['DATABASE']), exist_ok=True)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error):
    conn = g.pop('db', None)
    if conn:
        conn.close()

def execute(sql, params=()):
    conn = db()
    cur = conn.execute(sql, params)
    conn.commit()
    return cur

def query(sql, params=(), one=False):
    cur = db().execute(sql, params)
    rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows

def table_columns(table):
    return {row['name'] for row in query(f'PRAGMA table_info({table})')}

def ensure_column(table, column, definition):
    if column not in table_columns(table):
        execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')

def migrate_db():
    for column, definition in {
        'data_nascimento': 'TEXT', 'sexo': 'TEXT', 'cpf': 'TEXT',
        'altura_cadastro': 'REAL', 'peso_inicial': 'REAL',
        'peso_atual': 'REAL', 'meta_peso': 'REAL'
    }.items():
        ensure_column('alunos', column, definition)
    for column, definition in {
        'telefone': 'TEXT', 'instagram': 'TEXT', 'cref': 'TEXT', 'especialidade': 'TEXT'
    }.items():
        ensure_column('users', column, definition)
    for column, definition in {
        'percentual_gordura': 'REAL', 'massa_magra': 'REAL', 'peito': 'REAL', 'panturrilha': 'REAL'
    }.items():
        ensure_column('avaliacoes', column, definition)

def calcular_idade(data_nascimento):
    if not data_nascimento:
        return None
    try:
        nascimento = datetime.strptime(data_nascimento, '%Y-%m-%d').date()
        hoje = date.today()
        return hoje.year - nascimento.year - ((hoje.month, hoje.day) < (nascimento.month, nascimento.day))
    except (ValueError, TypeError):
        return None

def init_db():
    schema = r'''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        senha_hash TEXT NOT NULL,
        perfil TEXT NOT NULL CHECK(perfil IN ('admin','aluno')),
        ativo INTEGER DEFAULT 1,
        criado_em TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS alunos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        nome TEXT NOT NULL,
        telefone TEXT,
        email TEXT,
        objetivo TEXT,
        modalidade TEXT DEFAULT 'Híbrido',
        status TEXT DEFAULT 'Ativo',
        data_inicio TEXT,
        observacoes TEXT,
        foto TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS avaliacoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        aluno_id INTEGER NOT NULL,
        data_avaliacao TEXT NOT NULL,
        peso REAL,
        altura REAL,
        cintura REAL,
        quadril REAL,
        braco REAL,
        coxa REAL,
        observacoes TEXT,
        FOREIGN KEY(aluno_id) REFERENCES alunos(id)
    );
    CREATE TABLE IF NOT EXISTS mensalidades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        aluno_id INTEGER NOT NULL,
        mes TEXT NOT NULL,
        valor REAL NOT NULL,
        vencimento TEXT NOT NULL,
        status TEXT DEFAULT 'Pendente',
        comprovante TEXT,
        enviado_em TEXT,
        confirmado_em TEXT,
        observacao TEXT,
        FOREIGN KEY(aluno_id) REFERENCES alunos(id)
    );
    CREATE TABLE IF NOT EXISTS modelos_treino (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        foco TEXT,
        publico TEXT,
        descricao TEXT
    );
    CREATE TABLE IF NOT EXISTS treinos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        aluno_id INTEGER,
        modelo_id INTEGER,
        nome TEXT NOT NULL,
        tipo TEXT DEFAULT 'Personalizado',
        status TEXT DEFAULT 'Rascunho',
        dias_semana TEXT,
        criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
        enviado_em TEXT,
        observacoes TEXT,
        FOREIGN KEY(aluno_id) REFERENCES alunos(id),
        FOREIGN KEY(modelo_id) REFERENCES modelos_treino(id)
    );
    CREATE TABLE IF NOT EXISTS exercicios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        treino_id INTEGER NOT NULL,
        bloco TEXT NOT NULL,
        nome TEXT NOT NULL,
        grupo_muscular TEXT,
        series TEXT,
        repeticoes TEXT,
        carga TEXT,
        descanso TEXT,
        observacoes TEXT,
        ordem INTEGER DEFAULT 0,
        FOREIGN KEY(treino_id) REFERENCES treinos(id)
    );
    CREATE TABLE IF NOT EXISTS treino_execucoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        treino_id INTEGER NOT NULL,
        aluno_id INTEGER NOT NULL,
        data_execucao TEXT NOT NULL,
        status TEXT DEFAULT 'Em andamento',
        iniciado_em TEXT DEFAULT CURRENT_TIMESTAMP,
        finalizado_em TEXT,
        feedback TEXT,
        FOREIGN KEY(treino_id) REFERENCES treinos(id),
        FOREIGN KEY(aluno_id) REFERENCES alunos(id)
    );
    CREATE TABLE IF NOT EXISTS exercicio_execucoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        execucao_id INTEGER NOT NULL,
        exercicio_id INTEGER NOT NULL,
        concluido INTEGER DEFAULT 0,
        carga_real TEXT,
        reps_real TEXT,
        comentario TEXT,
        concluido_em TEXT,
        FOREIGN KEY(execucao_id) REFERENCES treino_execucoes(id),
        FOREIGN KEY(exercicio_id) REFERENCES exercicios(id)
    );
    CREATE TABLE IF NOT EXISTS notificacoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tipo TEXT NOT NULL,
        titulo TEXT NOT NULL,
        mensagem TEXT NOT NULL,
        lida INTEGER DEFAULT 0,
        criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
        link TEXT
    );
    '''
    db().executescript(schema)
    db().commit()
    migrate_db()
    seed_db()

def seed_db():
    if query('SELECT COUNT(*) c FROM users', one=True)['c'] > 0:
        return
    admin_hash = generate_password_hash('123456')
    aluno_hash = generate_password_hash('123456')
    execute('INSERT INTO users(nome,email,senha_hash,perfil) VALUES(?,?,?,?)', ('Personal Abreu','admin@metodoabreu.com',admin_hash,'admin'))
    cur = execute('INSERT INTO users(nome,email,senha_hash,perfil) VALUES(?,?,?,?)', ('Juliana Santos','aluno@metodoabreu.com',aluno_hash,'aluno'))
    aluno_user_id = cur.lastrowid
    execute('INSERT INTO alunos(user_id,nome,telefone,email,objetivo,modalidade,status,data_inicio,observacoes) VALUES(?,?,?,?,?,?,?,?,?)',
            (aluno_user_id,'Juliana Santos','(21) 99999-0000','aluno@metodoabreu.com','Emagrecimento, força e qualidade de vida','Híbrido','Ativo',str(date.today()-timedelta(days=45)),'Aluno 30+, foco em constância e evolução segura.'))
    aluno_id = query('SELECT id FROM alunos WHERE email=?', ('aluno@metodoabreu.com',), one=True)['id']
    execute('INSERT INTO avaliacoes(aluno_id,data_avaliacao,peso,altura,cintura,quadril,braco,coxa,observacoes) VALUES(?,?,?,?,?,?,?,?,?)',
            (aluno_id, str(date.today()-timedelta(days=30)), 73.5, 1.65, 84, 104, 31, 58, 'Primeira avaliação.'))
    execute('INSERT INTO avaliacoes(aluno_id,data_avaliacao,peso,altura,cintura,quadril,braco,coxa,observacoes) VALUES(?,?,?,?,?,?,?,?,?)',
            (aluno_id, str(date.today()), 71.8, 1.65, 81, 102, 31, 57, 'Boa evolução e maior disposição.'))
    execute('INSERT INTO mensalidades(aluno_id,mes,valor,vencimento,status) VALUES(?,?,?,?,?)', (aluno_id,'Junho/2026',150.00,str(date.today()+timedelta(days=5)),'Pendente'))
    modelos = [
        ('ABC 30+ Iniciante','Força, postura e emagrecimento','Mulheres 30+','Modelo base editável para adaptação individual.'),
        ('ABCD Hipertrofia Feminina','Ganho de massa e definição','Mulheres intermediárias','Divisão com foco em inferiores, glúteos e superiores.'),
        ('Full Body Online','Condicionamento e rotina','Consultoria online','Treino enxuto para execução em casa ou academia.'),
    ]
    for m in modelos:
        cur = execute('INSERT INTO modelos_treino(nome,foco,publico,descricao) VALUES(?,?,?,?)', m)
        mid = cur.lastrowid
        treino_cur = execute('INSERT INTO treinos(modelo_id,nome,tipo,status,dias_semana,observacoes) VALUES(?,?,?,?,?,?)', (mid,m[0],'Modelo','Modelo','Seg/Qua/Sex',m[3]))
        tid = treino_cur.lastrowid
        base = [
            ('A','Agachamento livre','Pernas/Glúteos','3','10-12','Moderada','60s','Priorizar postura e amplitude segura'),
            ('A','Leg press','Pernas','3','12','Progressiva','60s','Ajustar carga conforme execução'),
            ('B','Puxada frontal','Costas','3','10-12','Moderada','60s','Controle na descida'),
            ('B','Remada baixa','Costas','3','12','Moderada','60s','Manter tronco estável'),
            ('C','Supino máquina','Peito','3','10-12','Leve/moderada','60s','Execução confortável'),
            ('C','Desenvolvimento halteres','Ombros','3','10','Leve','60s','Sem dor articular'),
        ]
        for i, ex in enumerate(base, 1):
            execute('INSERT INTO exercicios(treino_id,bloco,nome,grupo_muscular,series,repeticoes,carga,descanso,observacoes,ordem) VALUES(?,?,?,?,?,?,?,?,?,?)', (tid,*ex,i))
    t = execute('INSERT INTO treinos(aluno_id,nome,tipo,status,dias_semana,observacoes) VALUES(?,?,?,?,?,?)', (aluno_id,'Treino ABC - Juliana','ABC','Enviado','Seg/Qua/Sex','Treino personalizado do ciclo atual.')).lastrowid
    for i, ex in enumerate([('A','Cadeira extensora','Quadríceps','3','12','Moderada','45s','Aquecimento controlado'),('A','Elevação pélvica','Glúteos','4','10','Progressiva','60s','Foco em contração'),('B','Puxada aberta','Costas','3','12','Moderada','60s','Controle'),('C','Esteira inclinada','Cardio','1','20 min','Leve','-','Zona confortável')], 1):
        execute('INSERT INTO exercicios(treino_id,bloco,nome,grupo_muscular,series,repeticoes,carga,descanso,observacoes,ordem) VALUES(?,?,?,?,?,?,?,?,?,?)', (t,*ex,i))

def current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    return query('SELECT * FROM users WHERE id=?', (uid,), one=True)

@app.context_processor
def inject():
    user = current_user()
    unread = 0
    if user and user['perfil'] == 'admin':
        unread = query('SELECT COUNT(*) c FROM notificacoes WHERE lida=0', one=True)['c']
    return {'current_user': user, 'unread_notifications': unread, 'whatsapp_link': WHATSAPP_LINK}

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user['perfil'] != 'admin':
            flash('Acesso restrito ao Personal Abreu.', 'warning')
            return redirect(url_for('dashboard'))
        return fn(*args, **kwargs)
    return wrapper

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_or_create_execucao(treino_id, aluno_id):
    hoje = date.today().isoformat()
    execucao = query("SELECT * FROM treino_execucoes WHERE treino_id=? AND aluno_id=? AND data_execucao=? ORDER BY id DESC", (treino_id, aluno_id, hoje), one=True)
    if execucao:
        return execucao
    eid = execute('INSERT INTO treino_execucoes(treino_id,aluno_id,data_execucao,status) VALUES(?,?,?,?)', (treino_id, aluno_id, hoje, 'Em andamento')).lastrowid
    exercicios = query('SELECT id FROM exercicios WHERE treino_id=? ORDER BY bloco, ordem', (treino_id,))
    for ex in exercicios:
        execute('INSERT INTO exercicio_execucoes(execucao_id,exercicio_id,concluido) VALUES(?,?,0)', (eid, ex['id']))
    return query('SELECT * FROM treino_execucoes WHERE id=?', (eid,), one=True)

def progresso_execucao(execucao_id):
    total = query('SELECT COUNT(*) c FROM exercicio_execucoes WHERE execucao_id=?', (execucao_id,), one=True)['c'] or 0
    done = query('SELECT COUNT(*) c FROM exercicio_execucoes WHERE execucao_id=? AND concluido=1', (execucao_id,), one=True)['c'] or 0
    pct = int((done / total) * 100) if total else 0
    return {'total': total, 'done': done, 'pct': pct}

@app.before_request
def before():
    init_db()

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/sobre')
def sobre():
    return render_template('sobre.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email','').strip().lower()
        senha = request.form.get('senha','')
        user = query('SELECT * FROM users WHERE email=? AND ativo=1', (email,), one=True)
        if user and check_password_hash(user['senha_hash'], senha):
            session['user_id'] = user['id']
            return redirect(url_for('dashboard'))
        flash('E-mail ou senha inválidos.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/dashboard')
@login_required
def dashboard():
    user = current_user()
    if user['perfil'] == 'admin':
        stats = {
            'alunos': query('SELECT COUNT(*) c FROM alunos', one=True)['c'],
            'pendentes': query("SELECT COUNT(*) c FROM mensalidades WHERE status IN ('Pendente','Aguardando confirmação','Vencido')", one=True)['c'],
            'receita': query("SELECT COALESCE(SUM(valor),0) s FROM mensalidades WHERE status='Pago'", one=True)['s'],
            'treinos': query('SELECT COUNT(*) c FROM treinos WHERE status=?', ('Enviado',), one=True)['c'],
            'online': query("SELECT COUNT(*) c FROM alunos WHERE modalidade IN ('Online','Híbrido')", one=True)['c'],
            'receita_prevista': query('SELECT COALESCE(SUM(valor),0) s FROM mensalidades', one=True)['s'],
        }
        mensalidades = query('SELECT m.*, a.nome aluno FROM mensalidades m JOIN alunos a ON a.id=m.aluno_id ORDER BY m.id DESC LIMIT 6')
        notifs = query('SELECT * FROM notificacoes ORDER BY id DESC LIMIT 5')
        return render_template('dashboard_admin.html', stats=stats, mensalidades=mensalidades, notifs=notifs)
    aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
    mensalidades = query('SELECT * FROM mensalidades WHERE aluno_id=? ORDER BY id DESC', (aluno['id'],)) if aluno else []
    treinos = query('SELECT * FROM treinos WHERE aluno_id=? ORDER BY id DESC', (aluno['id'],)) if aluno else []
    avaliacoes = query('SELECT * FROM avaliacoes WHERE aluno_id=? ORDER BY data_avaliacao DESC', (aluno['id'],)) if aluno else []
    ultima_execucao = query('SELECT te.*, t.nome treino_nome FROM treino_execucoes te JOIN treinos t ON t.id=te.treino_id WHERE te.aluno_id=? ORDER BY te.id DESC', (aluno['id'],), one=True) if aluno else None
    treinos_concluidos = query("SELECT COUNT(*) c FROM treino_execucoes WHERE aluno_id=? AND status='Concluído'", (aluno['id'],), one=True)['c'] if aluno else 0
    return render_template('dashboard_aluno.html', aluno=aluno, mensalidades=mensalidades, treinos=treinos, avaliacoes=avaliacoes, ultima_execucao=ultima_execucao, treinos_concluidos=treinos_concluidos)


@app.route('/admin/perfil', methods=['GET','POST'])
@login_required
@admin_required
def admin_perfil():
    user = current_user()
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        email = request.form.get('email', '').strip().lower()
        telefone = request.form.get('telefone', '').strip()
        instagram = request.form.get('instagram', '').strip()
        cref = request.form.get('cref', '').strip()
        especialidade = request.form.get('especialidade', '').strip()
        senha_atual = request.form.get('senha_atual', '')
        nova_senha = request.form.get('nova_senha', '')
        confirmar_senha = request.form.get('confirmar_senha', '')

        if not nome or not email:
            flash('Informe o nome e o e-mail do administrador.', 'warning')
            return redirect(url_for('admin_perfil'))

        try:
            execute('UPDATE users SET nome=?, email=?, telefone=?, instagram=?, cref=?, especialidade=? WHERE id=?', (nome, email, telefone, instagram, cref, especialidade, user['id']))
        except sqlite3.IntegrityError:
            flash('Este e-mail já está sendo utilizado por outro acesso.', 'warning')
            return redirect(url_for('admin_perfil'))

        if nova_senha or confirmar_senha or senha_atual:
            if not check_password_hash(user['senha_hash'], senha_atual):
                flash('A senha atual está incorreta. Os dados cadastrais foram salvos, mas a senha não foi alterada.', 'warning')
                return redirect(url_for('admin_perfil'))
            if len(nova_senha) < 6:
                flash('A nova senha deve ter pelo menos 6 caracteres.', 'warning')
                return redirect(url_for('admin_perfil'))
            if nova_senha != confirmar_senha:
                flash('A confirmação da nova senha não confere.', 'warning')
                return redirect(url_for('admin_perfil'))
            execute('UPDATE users SET senha_hash=? WHERE id=?', (generate_password_hash(nova_senha), user['id']))
            flash('Cadastro e senha do administrador atualizados com sucesso.', 'success')
        else:
            flash('Cadastro do administrador atualizado com sucesso.', 'success')
        return redirect(url_for('admin_perfil'))

    return render_template('admin_perfil.html')

@app.route('/alunos')
@login_required
@admin_required
def alunos():
    rows = query('SELECT * FROM alunos ORDER BY nome')
    return render_template('alunos.html', alunos=rows)

@app.route('/alunos/novo', methods=['GET','POST'])
@login_required
@admin_required
def aluno_novo():
    if request.method == 'POST':
        nome = request.form['nome'].strip()
        email = request.form.get('email','').strip().lower()
        telefone = request.form.get('telefone','').strip()
        objetivo = request.form.get('objetivo','').strip()
        modalidade = request.form.get('modalidade') or 'Híbrido'
        observacoes = request.form.get('observacoes','').strip()
        data_nascimento = request.form.get('data_nascimento') or None
        sexo = request.form.get('sexo') or None
        user_id = None
        if email:
            senha_hash = generate_password_hash('123456')
            try:
                user_id = execute('INSERT INTO users(nome,email,senha_hash,perfil) VALUES(?,?,?,?)', (nome,email,senha_hash,'aluno')).lastrowid
            except sqlite3.IntegrityError:
                u = query('SELECT id FROM users WHERE email=?', (email,), one=True)
                user_id = u['id'] if u else None
        sql = ('INSERT INTO alunos(user_id,nome,telefone,email,objetivo,modalidade,status,data_inicio,observacoes,data_nascimento,sexo) '
               'VALUES(?,?,?,?,?,?,?,?,?,?,?)')
        aluno_id = execute(sql, (user_id,nome,telefone,email,objetivo,modalidade,'Ativo',str(date.today()),observacoes,data_nascimento,sexo)).lastrowid
        flash('Aluno cadastrado com sucesso. Senha inicial: 123456', 'success')
        if request.form.get('avaliar_agora') == 'sim':
            return redirect(url_for('aluno_ficha', id=aluno_id, aba='avaliacoes', nova=1))
        return redirect(url_for('aluno_ficha', id=aluno_id))
    return render_template('aluno_form.html', aluno=None)

@app.route('/alunos/<int:id>/editar', methods=['GET','POST'])
@login_required
@admin_required
def aluno_editar(id):
    aluno = query('SELECT * FROM alunos WHERE id=?', (id,), one=True)
    if not aluno:
        flash('Aluno não encontrado.', 'danger')
        return redirect(url_for('alunos'))
    if request.method == 'POST':
        nome = request.form['nome'].strip()
        email = request.form.get('email','').strip().lower()
        telefone = request.form.get('telefone','').strip()
        objetivo = request.form.get('objetivo','').strip()
        modalidade = request.form.get('modalidade')
        status = request.form.get('status') or 'Ativo'
        observacoes = request.form.get('observacoes','').strip()
        data_nascimento = request.form.get('data_nascimento') or None
        sexo = request.form.get('sexo') or None
        cpf = request.form.get('cpf','').strip()
        altura_cadastro = request.form.get('altura_cadastro') or None
        peso_inicial = request.form.get('peso_inicial') or None
        peso_atual = request.form.get('peso_atual') or None
        meta_peso = request.form.get('meta_peso') or None
        nova_senha = request.form.get('nova_senha','').strip()
        user_id = aluno['user_id']
        if email:
            if user_id:
                try:
                    execute('UPDATE users SET nome=?, email=?, ativo=? WHERE id=?', (nome, email, 1 if status=='Ativo' else 0, user_id))
                except sqlite3.IntegrityError:
                    flash('Este e-mail já está em uso por outro acesso.', 'warning')
                    return redirect(url_for('aluno_editar', id=id))
            else:
                try:
                    user_id = execute('INSERT INTO users(nome,email,senha_hash,perfil,ativo) VALUES(?,?,?,?,?)', (nome,email,generate_password_hash('123456'),'aluno',1 if status=='Ativo' else 0)).lastrowid
                except sqlite3.IntegrityError:
                    u = query('SELECT id FROM users WHERE email=?', (email,), one=True)
                    user_id = u['id'] if u else None
            if nova_senha and user_id:
                execute('UPDATE users SET senha_hash=? WHERE id=?', (generate_password_hash(nova_senha), user_id))
        sql = ('UPDATE alunos SET user_id=?, nome=?, telefone=?, email=?, objetivo=?, modalidade=?, status=?, observacoes=?, '
               'data_nascimento=?, sexo=?, cpf=?, altura_cadastro=?, peso_inicial=?, peso_atual=?, meta_peso=? WHERE id=?')
        execute(sql, (user_id,nome,telefone,email,objetivo,modalidade,status,observacoes,data_nascimento,sexo,cpf,altura_cadastro,peso_inicial,peso_atual,meta_peso,id))
        flash('Aluno atualizado com sucesso.', 'success')
        return redirect(url_for('aluno_ficha', id=id))
    return render_template('aluno_form.html', aluno=aluno)

@app.route('/alunos/<int:id>/ficha')
@login_required
@admin_required
def aluno_ficha(id):
    aluno = query('SELECT * FROM alunos WHERE id=?', (id,), one=True)
    if not aluno:
        flash('Aluno não encontrado.', 'danger')
        return redirect(url_for('alunos'))
    avaliacoes_rows = query('SELECT * FROM avaliacoes WHERE aluno_id=? ORDER BY data_avaliacao ASC, id ASC', (id,))
    mensalidades = query('SELECT * FROM mensalidades WHERE aluno_id=? ORDER BY vencimento DESC, id DESC', (id,))
    treinos_rows = query('SELECT * FROM treinos WHERE aluno_id=? ORDER BY id DESC', (id,))
    execucoes = query('SELECT te.*, t.nome treino_nome FROM treino_execucoes te JOIN treinos t ON t.id=te.treino_id WHERE te.aluno_id=? ORDER BY te.id DESC', (id,))
    ultima = avaliacoes_rows[-1] if avaliacoes_rows else None
    primeira = avaliacoes_rows[0] if avaliacoes_rows else None
    idade = calcular_idade(aluno['data_nascimento'])
    peso_atual = ultima['peso'] if ultima and ultima['peso'] is not None else aluno['peso_atual']
    altura = ultima['altura'] if ultima and ultima['altura'] is not None else aluno['altura_cadastro']
    imc = round(peso_atual / (altura * altura), 1) if peso_atual and altura else None
    chart = {
        'labels': [r['data_avaliacao'] for r in avaliacoes_rows],
        'peso': [r['peso'] for r in avaliacoes_rows],
        'cintura': [r['cintura'] for r in avaliacoes_rows],
        'gordura': [r['percentual_gordura'] for r in avaliacoes_rows],
        'massa_magra': [r['massa_magra'] for r in avaliacoes_rows]
    }
    financeiro = {
        'total': sum(float(m['valor'] or 0) for m in mensalidades),
        'pago': sum(float(m['valor'] or 0) for m in mensalidades if m['status']=='Pago'),
        'pendente': sum(float(m['valor'] or 0) for m in mensalidades if m['status']!='Pago')
    }
    return render_template('aluno_ficha.html', aluno=aluno, idade=idade, avaliacoes=avaliacoes_rows, mensalidades=mensalidades,
                           treinos=treinos_rows, execucoes=execucoes, ultima=ultima, primeira=primeira, imc=imc, chart=chart,
                           financeiro=financeiro, aba=request.args.get('aba','resumo'), abrir_avaliacao=request.args.get('nova')=='1')

@app.route('/alunos/<int:id>/avaliacao', methods=['POST'])
@login_required
@admin_required
def aluno_avaliacao_nova(id):
    sql = ('INSERT INTO avaliacoes(aluno_id,data_avaliacao,peso,altura,cintura,quadril,braco,coxa,observacoes,percentual_gordura,massa_magra,peito,panturrilha) '
           'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)')
    execute(sql, (id, request.form.get('data_avaliacao') or date.today().isoformat(), request.form.get('peso') or None,
                  request.form.get('altura') or None, request.form.get('cintura') or None, request.form.get('quadril') or None,
                  request.form.get('braco') or None, request.form.get('coxa') or None, request.form.get('observacoes'),
                  request.form.get('percentual_gordura') or None, request.form.get('massa_magra') or None,
                  request.form.get('peito') or None, request.form.get('panturrilha') or None))
    execute('UPDATE alunos SET peso_atual=COALESCE(?,peso_atual), altura_cadastro=COALESCE(?,altura_cadastro) WHERE id=?',
            (request.form.get('peso') or None, request.form.get('altura') or None, id))
    flash('Avaliação adicionada à ficha do aluno.', 'success')
    return redirect(url_for('aluno_ficha', id=id, aba='avaliacoes'))

@app.route('/alunos/<int:id>/status/<acao>', methods=['POST'])
@login_required
@admin_required
def aluno_status(id, acao):
    aluno = query('SELECT * FROM alunos WHERE id=?', (id,), one=True)
    if not aluno:
        flash('Aluno não encontrado.', 'danger')
        return redirect(url_for('alunos'))
    novo_status = 'Cancelado' if acao == 'cancelar' else 'Ativo'
    execute('UPDATE alunos SET status=? WHERE id=?', (novo_status, id))
    if aluno['user_id']:
        execute('UPDATE users SET ativo=? WHERE id=?', (1 if novo_status=='Ativo' else 0, aluno['user_id']))
    flash(f'Assinatura de {aluno["nome"]} atualizada para {novo_status}.', 'success')
    return redirect(url_for('alunos'))

@app.route('/alunos/<int:id>/reset-senha', methods=['POST'])
@login_required
@admin_required
def aluno_reset_senha(id):
    aluno = query('SELECT * FROM alunos WHERE id=?', (id,), one=True)
    if not aluno:
        flash('Aluno não encontrado.', 'danger')
        return redirect(url_for('alunos'))
    user_id = aluno['user_id']
    if not user_id and aluno['email']:
        try:
            user_id = execute('INSERT INTO users(nome,email,senha_hash,perfil,ativo) VALUES(?,?,?,?,?)', (aluno['nome'],aluno['email'].strip().lower(),generate_password_hash('123456'),'aluno',1)).lastrowid
            execute('UPDATE alunos SET user_id=? WHERE id=?', (user_id, id))
        except sqlite3.IntegrityError:
            u = query('SELECT id FROM users WHERE email=?', (aluno['email'].strip().lower(),), one=True)
            user_id = u['id'] if u else None
    if not user_id:
        flash('Informe um e-mail para o aluno antes de redefinir a senha.', 'warning')
        return redirect(url_for('alunos'))
    execute('UPDATE users SET senha_hash=?, ativo=1 WHERE id=?', (generate_password_hash('123456'), user_id))
    flash(f'Senha de {aluno["nome"]} redefinida para 123456.', 'success')
    return redirect(url_for('alunos'))

@app.route('/financeiro')
@login_required
def financeiro():
    user = current_user()
    if user['perfil'] == 'admin':
        rows = query('SELECT m.*, a.nome aluno FROM mensalidades m JOIN alunos a ON a.id=m.aluno_id ORDER BY m.id DESC')
        alunos_rows = query('SELECT id,nome FROM alunos ORDER BY nome')
        return render_template('financeiro_admin.html', mensalidades=rows, alunos=alunos_rows)
    aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
    rows = query('SELECT * FROM mensalidades WHERE aluno_id=? ORDER BY id DESC', (aluno['id'],)) if aluno else []
    return render_template('financeiro_aluno.html', mensalidades=rows)

@app.route('/financeiro/nova', methods=['POST'])
@login_required
@admin_required
def mensalidade_nova():
    execute('INSERT INTO mensalidades(aluno_id,mes,valor,vencimento,status) VALUES(?,?,?,?,?)', (request.form['aluno_id'], request.form['mes'], float(request.form['valor']), request.form['vencimento'], 'Pendente'))
    flash('Mensalidade criada.', 'success')
    return redirect(url_for('financeiro'))

@app.route('/financeiro/<int:id>/comprovante', methods=['POST'])
@login_required
def enviar_comprovante(id):
    user = current_user()
    mensalidade = query('SELECT * FROM mensalidades WHERE id=?', (id,), one=True)
    if not mensalidade:
        flash('Mensalidade não encontrada.', 'danger')
        return redirect(url_for('financeiro'))
    if user['perfil'] == 'aluno':
        aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
        if not aluno or aluno['id'] != mensalidade['aluno_id']:
            flash('Acesso negado.', 'danger')
            return redirect(url_for('financeiro'))
    file = request.files.get('comprovante')
    if not file or file.filename == '' or not allowed_file(file.filename):
        flash('Envie um arquivo válido: PNG, JPG, WEBP ou PDF.', 'warning')
        return redirect(url_for('financeiro'))
    filename = f"comprovante_{id}_{int(datetime.now().timestamp())}_{secure_filename(file.filename)}"
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    execute("UPDATE mensalidades SET comprovante=?, enviado_em=?, status='Aguardando confirmação' WHERE id=?", (filename, datetime.now().strftime('%d/%m/%Y %H:%M'), id))
    aluno_nome = query('SELECT nome FROM alunos WHERE id=?', (mensalidade['aluno_id'],), one=True)['nome']
    execute('INSERT INTO notificacoes(tipo,titulo,mensagem,link) VALUES(?,?,?,?)', ('pagamento','Novo comprovante recebido', f'{aluno_nome} enviou um comprovante para {mensalidade["mes"]}.', url_for('financeiro')))
    flash('Comprovante enviado. Status: Aguardando confirmação de pagamento.', 'success')
    return redirect(url_for('financeiro'))

@app.route('/financeiro/<int:id>/<acao>', methods=['POST'])
@login_required
@admin_required
def validar_pagamento(id, acao):
    status = 'Pago' if acao == 'aprovar' else 'Recusado'
    execute('UPDATE mensalidades SET status=?, confirmado_em=?, observacao=? WHERE id=?', (status, datetime.now().strftime('%d/%m/%Y %H:%M'), request.form.get('observacao',''), id))
    flash(f'Pagamento marcado como {status}.', 'success')
    return redirect(url_for('financeiro'))

@app.route('/treinos')
@login_required
def treinos():
    user = current_user()
    if user['perfil'] == 'admin':
        rows = query('SELECT t.*, a.nome aluno FROM treinos t LEFT JOIN alunos a ON a.id=t.aluno_id ORDER BY t.id DESC')
        modelos = query("SELECT * FROM treinos WHERE status='Modelo' ORDER BY nome")
        alunos_rows = query('SELECT id,nome FROM alunos ORDER BY nome')
        return render_template('treinos_admin.html', treinos=rows, modelos=modelos, alunos=alunos_rows)
    aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
    rows = query('SELECT * FROM treinos WHERE aluno_id=? AND status=? ORDER BY id DESC', (aluno['id'],'Enviado')) if aluno else []
    return render_template('treinos_aluno.html', treinos=rows)

@app.route('/treinos/criar', methods=['POST'])
@login_required
@admin_required
def criar_treino():
    modelo_treino_id = request.form.get('modelo_treino_id')
    aluno_id = request.form.get('aluno_id') or None
    nome = request.form.get('nome') or 'Novo treino personalizado'
    tipo = request.form.get('tipo') or 'Personalizado'
    status = 'Rascunho'
    new_id = execute('INSERT INTO treinos(aluno_id,nome,tipo,status,dias_semana,observacoes) VALUES(?,?,?,?,?,?)', (aluno_id,nome,tipo,status,request.form.get('dias_semana',''),request.form.get('observacoes',''))).lastrowid
    if modelo_treino_id:
        exs = query('SELECT * FROM exercicios WHERE treino_id=? ORDER BY bloco, ordem', (modelo_treino_id,))
        for ex in exs:
            execute('INSERT INTO exercicios(treino_id,bloco,nome,grupo_muscular,series,repeticoes,carga,descanso,observacoes,ordem) VALUES(?,?,?,?,?,?,?,?,?,?)', (new_id,ex['bloco'],ex['nome'],ex['grupo_muscular'],ex['series'],ex['repeticoes'],ex['carga'],ex['descanso'],ex['observacoes'],ex['ordem']))
    flash('Treino criado. Agora você pode editar os exercícios.', 'success')
    return redirect(url_for('treino_editar', id=new_id))

@app.route('/treinos/<int:id>', methods=['GET','POST'])
@login_required
def treino_editar(id):
    user = current_user()
    treino = query('SELECT t.*, a.nome aluno FROM treinos t LEFT JOIN alunos a ON a.id=t.aluno_id WHERE t.id=?', (id,), one=True)
    if not treino:
        flash('Treino não encontrado.', 'danger')
        return redirect(url_for('treinos'))
    if user['perfil'] == 'aluno':
        aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
        if not aluno or aluno['id'] != treino['aluno_id'] or treino['status'] != 'Enviado':
            flash('Acesso negado.', 'danger')
            return redirect(url_for('treinos'))
        return redirect(url_for('executar_treino', id=id))
    if request.method == 'POST':
        execute('UPDATE treinos SET nome=?, tipo=?, dias_semana=?, observacoes=?, aluno_id=? WHERE id=?', (request.form['nome'], request.form.get('tipo'), request.form.get('dias_semana'), request.form.get('observacoes'), request.form.get('aluno_id') or None, id))
        flash('Treino atualizado.', 'success')
        return redirect(url_for('treino_editar', id=id))
    exs = query('SELECT * FROM exercicios WHERE treino_id=? ORDER BY bloco, ordem', (id,))
    alunos_rows = query('SELECT id,nome FROM alunos ORDER BY nome')
    return render_template('treino_editar.html', treino=treino, exercicios=exs, alunos=alunos_rows)

@app.route('/treinos/<int:id>/exercicio', methods=['POST'])
@login_required
@admin_required
def exercicio_add(id):
    execute('INSERT INTO exercicios(treino_id,bloco,nome,grupo_muscular,series,repeticoes,carga,descanso,observacoes,ordem) VALUES(?,?,?,?,?,?,?,?,?,?)', (id, request.form['bloco'], request.form['nome'], request.form.get('grupo_muscular'), request.form.get('series'), request.form.get('repeticoes'), request.form.get('carga'), request.form.get('descanso'), request.form.get('observacoes'), int(request.form.get('ordem') or 99)))
    flash('Exercício adicionado.', 'success')
    return redirect(url_for('treino_editar', id=id))

@app.route('/exercicio/<int:id>/remover', methods=['POST'])
@login_required
@admin_required
def exercicio_remover(id):
    ex = query('SELECT * FROM exercicios WHERE id=?', (id,), one=True)
    tid = ex['treino_id']
    execute('DELETE FROM exercicios WHERE id=?', (id,))
    flash('Exercício removido.', 'success')
    return redirect(url_for('treino_editar', id=tid))

@app.route('/treinos/<int:id>/enviar', methods=['POST'])
@login_required
@admin_required
def enviar_treino(id):
    execute("UPDATE treinos SET status='Enviado', enviado_em=? WHERE id=?", (datetime.now().strftime('%d/%m/%Y %H:%M'), id))
    flash('Treino enviado para o aluno.', 'success')
    return redirect(url_for('treino_editar', id=id))

@app.route('/aluno/treinos/<int:id>/executar')
@login_required
def executar_treino(id):
    user = current_user()
    if user['perfil'] != 'aluno':
        return redirect(url_for('treino_editar', id=id))
    aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
    treino = query('SELECT * FROM treinos WHERE id=? AND aluno_id=? AND status=?', (id, aluno['id'], 'Enviado'), one=True)
    if not treino:
        flash('Treino não encontrado ou ainda não enviado.', 'warning')
        return redirect(url_for('treinos'))
    execucao = get_or_create_execucao(id, aluno['id'])
    rows = query('''
        SELECT ex.*, ee.concluido, ee.carga_real, ee.reps_real, ee.comentario, ee.concluido_em
        FROM exercicios ex
        LEFT JOIN exercicio_execucoes ee ON ee.exercicio_id=ex.id AND ee.execucao_id=?
        WHERE ex.treino_id=?
        ORDER BY ex.bloco, ex.ordem
    ''', (execucao['id'], id))
    prog = progresso_execucao(execucao['id'])
    return render_template('treino_executar.html', treino=treino, execucao=execucao, exercicios=rows, progresso=prog)

@app.route('/aluno/execucao/<int:execucao_id>/exercicio/<int:exercicio_id>/toggle', methods=['POST'])
@login_required
def toggle_exercicio(execucao_id, exercicio_id):
    user = current_user()
    if user['perfil'] != 'aluno':
        flash('Ação disponível apenas para alunos.', 'warning')
        return redirect(url_for('dashboard'))
    aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
    execucao = query('SELECT * FROM treino_execucoes WHERE id=? AND aluno_id=?', (execucao_id, aluno['id']), one=True)
    if not execucao:
        flash('Execução não encontrada.', 'danger')
        return redirect(url_for('treinos'))
    row = query('SELECT * FROM exercicio_execucoes WHERE execucao_id=? AND exercicio_id=?', (execucao_id, exercicio_id), one=True)
    carga_real = request.form.get('carga_real')
    reps_real = request.form.get('reps_real')
    comentario = request.form.get('comentario')
    if row and row['concluido']:
        execute('UPDATE exercicio_execucoes SET concluido=0, concluido_em=NULL, carga_real=?, reps_real=?, comentario=? WHERE execucao_id=? AND exercicio_id=?', (carga_real, reps_real, comentario, execucao_id, exercicio_id))
        flash('Exercício marcado como pendente.', 'info')
    else:
        execute('UPDATE exercicio_execucoes SET concluido=1, concluido_em=?, carga_real=?, reps_real=?, comentario=? WHERE execucao_id=? AND exercicio_id=?', (datetime.now().strftime('%d/%m/%Y %H:%M'), carga_real, reps_real, comentario, execucao_id, exercicio_id))
        flash('Exercício concluído. Excelente!', 'success')
    return redirect(url_for('executar_treino', id=execucao['treino_id']))

@app.route('/aluno/execucao/<int:execucao_id>/finalizar', methods=['POST'])
@login_required
def finalizar_execucao(execucao_id):
    user = current_user()
    if user['perfil'] != 'aluno':
        return redirect(url_for('dashboard'))
    aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
    execucao = query('SELECT te.*, t.nome treino_nome FROM treino_execucoes te JOIN treinos t ON t.id=te.treino_id WHERE te.id=? AND te.aluno_id=?', (execucao_id, aluno['id']), one=True)
    if not execucao:
        flash('Execução não encontrada.', 'danger')
        return redirect(url_for('treinos'))
    prog = progresso_execucao(execucao_id)
    if prog['done'] < prog['total']:
        flash('Você ainda tem exercícios pendentes. Conclua todos ou volte depois.', 'warning')
        return redirect(url_for('executar_treino', id=execucao['treino_id']))
    feedback = request.form.get('feedback', '')
    execute("UPDATE treino_execucoes SET status='Concluído', finalizado_em=?, feedback=? WHERE id=?", (datetime.now().strftime('%d/%m/%Y %H:%M'), feedback, execucao_id))
    execute('INSERT INTO notificacoes(tipo,titulo,mensagem,link) VALUES(?,?,?,?)', ('treino','Treino concluído', f'{aluno["nome"]} concluiu o treino {execucao["treino_nome"]}.', url_for('relatorios')))
    flash('Treino finalizado. Parabéns pela constância!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/avaliacoes')
@login_required
def avaliacoes():
    user = current_user()
    if user['perfil'] == 'admin':
        rows = query('SELECT av.*, a.nome aluno FROM avaliacoes av JOIN alunos a ON a.id=av.aluno_id ORDER BY av.data_avaliacao DESC')
        alunos_rows = query('SELECT id,nome FROM alunos ORDER BY nome')
        return render_template('avaliacoes_admin.html', avaliacoes=rows, alunos=alunos_rows)
    aluno = query('SELECT * FROM alunos WHERE user_id=?', (user['id'],), one=True)
    rows = query('SELECT * FROM avaliacoes WHERE aluno_id=? ORDER BY data_avaliacao DESC', (aluno['id'],)) if aluno else []
    return render_template('avaliacoes_aluno.html', avaliacoes=rows)

@app.route('/avaliacoes/nova', methods=['POST'])
@login_required
@admin_required
def avaliacao_nova():
    execute('INSERT INTO avaliacoes(aluno_id,data_avaliacao,peso,altura,cintura,quadril,braco,coxa,observacoes) VALUES(?,?,?,?,?,?,?,?,?)', (request.form['aluno_id'], request.form['data_avaliacao'], request.form.get('peso') or None, request.form.get('altura') or None, request.form.get('cintura') or None, request.form.get('quadril') or None, request.form.get('braco') or None, request.form.get('coxa') or None, request.form.get('observacoes')))
    flash('Avaliação registrada.', 'success')
    return redirect(url_for('avaliacoes'))

@app.route('/notificacoes/marcar-lidas', methods=['POST'])
@login_required
@admin_required
def marcar_notificacoes():
    execute('UPDATE notificacoes SET lida=1')
    flash('Notificações marcadas como lidas.', 'success')
    return redirect(url_for('dashboard'))

@app.route('/consultoria')
@login_required
@admin_required
def consultoria():
    rows = query("SELECT * FROM alunos WHERE modalidade IN ('Online','Híbrido') ORDER BY nome")
    return render_template('consultoria.html', alunos=rows)

@app.route('/relatorios')
@login_required
@admin_required
def relatorios():
    stats = {
        'alunos': query('SELECT COUNT(*) c FROM alunos', one=True)['c'],
        'ativos': query("SELECT COUNT(*) c FROM alunos WHERE status='Ativo'", one=True)['c'],
        'online': query("SELECT COUNT(*) c FROM alunos WHERE modalidade IN ('Online','Híbrido')", one=True)['c'],
        'receita': query("SELECT COALESCE(SUM(valor),0) s FROM mensalidades WHERE status='Pago'", one=True)['s'],
        'pendencias': query("SELECT COUNT(*) c FROM mensalidades WHERE status IN ('Pendente','Aguardando confirmação','Vencido')", one=True)['c'],
        'treinos': query("SELECT COUNT(*) c FROM treinos WHERE status='Enviado'", one=True)['c'],
    }
    alunos_rows = query('SELECT a.*, (SELECT COUNT(*) FROM treinos t WHERE t.aluno_id=a.id) treinos, (SELECT COUNT(*) FROM avaliacoes av WHERE av.aluno_id=a.id) avaliacoes FROM alunos a ORDER BY nome')
    financeiro_rows = query('SELECT m.*, a.nome aluno FROM mensalidades m JOIN alunos a ON a.id=m.aluno_id ORDER BY m.id DESC')
    return render_template('relatorios.html', stats=stats, alunos=alunos_rows, mensalidades=financeiro_rows)

if __name__ == '__main__':
    with app.app_context():
        init_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)
