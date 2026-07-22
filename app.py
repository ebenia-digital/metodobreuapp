import os
import sqlite3
from datetime import datetime, date, timedelta
from urllib.parse import quote_plus
import re
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, session, flash, g

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')
STATIC_DIR = os.path.join(BASE_DIR, 'static')

# Usa caminhos absolutos para que o Flask encontre os arquivos mesmo quando o
# aplicativo é iniciado por um atalho, terminal ou pasta de trabalho diferente.
app = Flask(__name__, template_folder=TEMPLATES_DIR, static_folder=STATIC_DIR)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'metodo-abreu-dev-key')
app.config['DATABASE'] = os.path.join(BASE_DIR, 'instance', 'metodo_abreu.db')
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static', 'uploads', 'comprovantes')
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'webp'}
WHATSAPP_LINK = 'https://wa.me/5521975141125?text=Ol%C3%A1%20Abreu!%20Conheci%20o%20M%C3%A9todo%20Abreu%20Performance%20e%20gostaria%20de%20saber%20mais%20sobre%20os%20treinos.'


OBJETIVOS_PADRAO = [
    'Emagrecimento', 'Hipertrofia', 'Força', 'Condicionamento físico',
    'Saúde e qualidade de vida', 'Mobilidade', 'Definição muscular',
    'Preparação esportiva', 'Reabilitação acompanhada', 'Postura e estabilidade'
]

EXERCICIOS_CATALOGO = {
    'Peito': ['Supino reto com barra','Supino inclinado com halteres','Supino máquina','Crucifixo com halteres','Crossover no cabo','Flexão de braços'],
    'Costas': ['Puxada frontal','Remada baixa','Remada curvada com barra','Remada unilateral com halter','Pulldown no cabo','Barra fixa assistida'],
    'Ombros': ['Desenvolvimento com halteres','Desenvolvimento máquina','Elevação lateral','Elevação frontal','Crucifixo inverso','Face pull'],
    'Braços': ['Rosca direta','Rosca alternada','Rosca martelo','Tríceps na polia','Tríceps francês','Tríceps testa'],
    'Trapézio': ['Encolhimento com halteres','Encolhimento com barra','Remada alta no cabo','Face pull'],
    'Inferiores': ['Agachamento livre','Agachamento no smith','Leg press 45°','Cadeira extensora','Mesa flexora','Cadeira flexora','Stiff com barra','Levantamento terra romeno','Elevação pélvica','Cadeira abdutora','Cadeira adutora','Panturrilha em pé'],
    'Abdômen': ['Prancha frontal','Prancha lateral','Abdominal supra','Abdominal infra','Abdominal na polia','Dead bug'],
    'Cardio': ['Caminhada na esteira','Corrida na esteira','Bicicleta ergométrica','Elíptico','Remo ergométrico','Escada'],
    'Corpo inteiro': ['Burpee adaptado','Agachamento com desenvolvimento','Kettlebell swing','Farmers walk','Circuito funcional'],
    'Mobilidade': ['Mobilidade de quadril','Mobilidade de tornozelo','Mobilidade torácica','Alongamento dinâmico de ombros','Cat-camel'],
    'Aquecimento': ['Caminhada leve','Bicicleta leve','Mobilidade geral','Ativação de glúteos','Ativação escapular']
}

def video_busca_url(nome):
    return 'https://www.youtube.com/results?search_query=' + quote_plus(f'{nome} execução correta exercício')

def recomendacoes_negocio(objetivos, imc=None):
    tags = {x.strip().lower() for x in (objetivos or '').split(',') if x.strip()}
    recomendacoes = []
    if 'emagrecimento' in tags or (imc is not None and imc >= 30):
        recomendacoes.append('Priorize exercícios de baixo impacto, grandes grupos musculares e progressão gradual de cardio, respeitando avaliação e limitações individuais.')
    if 'hipertrofia' in tags or 'definição muscular' in tags:
        recomendacoes.append('Combine exercícios multiarticulares e isoladores, com progressão de carga, volume controlado e registro de execução.')
    if 'força' in tags:
        recomendacoes.append('Use movimentos básicos com técnica estável, séries de aproximação e aumento gradual de carga.')
    if 'mobilidade' in tags or 'postura e estabilidade' in tags:
        recomendacoes.append('Inclua mobilidade, estabilidade de core e exercícios corretivos definidos pelo profissional.')
    if 'condicionamento físico' in tags or 'saúde e qualidade de vida' in tags:
        recomendacoes.append('Equilibre resistência muscular, cardio e mobilidade, com intensidade compatível com o nível atual.')
    return recomendacoes or ['Monte o treino conforme avaliação, experiência, disponibilidade e resposta individual do aluno.']



def validar_arquivos_essenciais():
    arquivos = [
        os.path.join(TEMPLATES_DIR, 'base.html'),
        os.path.join(TEMPLATES_DIR, 'components.html'),
        os.path.join(TEMPLATES_DIR, 'acompanhamento.html'),
        os.path.join(STATIC_DIR, 'css', 'style.css'),
        os.path.join(STATIC_DIR, 'js', 'app.js'),
    ]
    ausentes = [os.path.relpath(caminho, BASE_DIR) for caminho in arquivos if not os.path.isfile(caminho)]
    if ausentes:
        raise RuntimeError(
            'Instalação incompleta. Extraia novamente o ZIP inteiro. Arquivos ausentes: '
            + ', '.join(ausentes)
        )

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
        'peso_atual': 'REAL', 'meta_peso': 'REAL', 'data_cancelamento': 'TEXT'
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
    for column, definition in {
        'dia_semana': 'TEXT',
        'tipo_carga': "TEXT DEFAULT 'Livre / orientação'",
        'carga_esquerda': 'REAL',
        'carga_direita': 'REAL',
        'peso_barra': 'REAL',
        'carga_total': 'REAL',
        'aquecimento_series': 'TEXT',
        'aquecimento_repeticoes': 'TEXT',
        'aquecimento_carga': 'TEXT',
        'reconhecimento_series': 'TEXT',
        'reconhecimento_repeticoes': 'TEXT',
        'reconhecimento_carga': 'TEXT',
        'catalogo_id': 'TEXT',
        'video_url': 'TEXT'
    }.items():
        ensure_column('exercicios', column, definition)

def calcular_idade(data_nascimento):
    if not data_nascimento:
        return None
    try:
        nascimento = datetime.strptime(data_nascimento, '%Y-%m-%d').date()
        hoje = date.today()
        return hoje.year - nascimento.year - ((hoje.month, hoje.day) < (nascimento.month, nascimento.day))
    except (ValueError, TypeError):
        return None

def parse_int(value, default=99):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default

def dia_semana_atual(data_ref=None):
    data_ref = data_ref or date.today()
    return ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo'][data_ref.weekday()]

def exercicios_do_dia(treino_id, data_ref=None):
    dia = dia_semana_atual(data_ref)
    rows = query('SELECT * FROM exercicios WHERE treino_id=? ORDER BY bloco, ordem, id', (treino_id,))
    especificos = [r for r in rows if (r['dia_semana'] or '').strip()]
    if not especificos:
        return rows
    return [r for r in rows if not (r['dia_semana'] or '').strip() or r['dia_semana'] == dia]

def clone_treino_para_aluno(treino, aluno_id):
    novo_id = execute(
        'INSERT INTO treinos(aluno_id,modelo_id,nome,tipo,status,dias_semana,criado_em,enviado_em,observacoes) VALUES(?,?,?,?,?,?,?,?,?)',
        (aluno_id, treino['modelo_id'], treino['nome'], 'Personalizado' if treino['tipo']=='Modelo' else treino['tipo'],
         'Enviado', treino['dias_semana'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
         datetime.now().strftime('%d/%m/%Y %H:%M'), treino['observacoes'])
    ).lastrowid
    for ex in query('SELECT * FROM exercicios WHERE treino_id=? ORDER BY bloco, ordem, id', (treino['id'],)):
        execute('''INSERT INTO exercicios(
                    treino_id,bloco,nome,grupo_muscular,series,repeticoes,carga,descanso,observacoes,ordem,dia_semana,
                    tipo_carga,carga_esquerda,carga_direita,peso_barra,carga_total,
                    aquecimento_series,aquecimento_repeticoes,aquecimento_carga,
                    reconhecimento_series,reconhecimento_repeticoes,reconhecimento_carga,catalogo_id,video_url
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (novo_id, ex['bloco'], ex['nome'], ex['grupo_muscular'], ex['series'], ex['repeticoes'], ex['carga'],
                 ex['descanso'], ex['observacoes'], ex['ordem'], ex['dia_semana'],
                 ex['tipo_carga'], ex['carga_esquerda'], ex['carga_direita'], ex['peso_barra'], ex['carga_total'],
                 ex['aquecimento_series'], ex['aquecimento_repeticoes'], ex['aquecimento_carga'],
                 ex['reconhecimento_series'], ex['reconhecimento_repeticoes'], ex['reconhecimento_carga'], ex['catalogo_id'], ex['video_url']))
    return novo_id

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
    exercicios = exercicios_do_dia(treino_id)
    for ex in exercicios:
        execute('INSERT INTO exercicio_execucoes(execucao_id,exercicio_id,concluido) VALUES(?,?,0)', (eid, ex['id']))
    return query('SELECT * FROM treino_execucoes WHERE id=?', (eid,), one=True)

def progresso_execucao(execucao_id):
    total = query('SELECT COUNT(*) c FROM exercicio_execucoes WHERE execucao_id=?', (execucao_id,), one=True)['c'] or 0
    done = query('SELECT COUNT(*) c FROM exercicio_execucoes WHERE execucao_id=? AND concluido=1', (execucao_id,), one=True)['c'] or 0
    pct = int((done / total) * 100) if total else 0
    return {'total': total, 'done': done, 'pct': pct}


def _dia_corresponde(valor, data_ref):
    """Compara textos como Terça, Ter, Seg/Qua/Sex com a data informada."""
    if not valor:
        return False
    nomes = {
        0: ('segunda', 'seg'), 1: ('terça', 'terca', 'ter'), 2: ('quarta', 'qua'),
        3: ('quinta', 'qui'), 4: ('sexta', 'sex'), 5: ('sábado', 'sabado', 'sáb', 'sab'),
        6: ('domingo', 'dom')
    }
    texto = str(valor).lower().replace('–', '/').replace('-', '/').replace(',', '/').replace(';', '/')
    partes = [p.strip() for p in texto.split('/') if p.strip()]
    return any(p in nomes[data_ref.weekday()] for p in partes)


def treino_programado_no_dia(treino, data_ref):
    """Determina a programação usando o treino e, principalmente, os exercícios.

    Em versões anteriores, a Central consultava somente ``treinos.dias_semana``.
    Quando o Abreu definia o dia diretamente nos exercícios (ex.: Terça), o treino
    era executado e aparecia no histórico, mas ficava fora dos indicadores do dia.
    """
    dias_treino = (treino['dias_semana'] or '').strip()
    exercicios = query(
        'SELECT dia_semana FROM exercicios WHERE treino_id=? ORDER BY id',
        (treino['id'],)
    )
    dias_exercicios = [
        (ex['dia_semana'] or '').strip()
        for ex in exercicios
        if (ex['dia_semana'] or '').strip()
    ]

    # Quando há dias definidos por exercício, eles são a fonte mais específica.
    if dias_exercicios:
        return any(_dia_corresponde(dia, data_ref) for dia in dias_exercicios)

    # Sem programação por exercício, usa a programação geral do treino.
    if dias_treino:
        return _dia_corresponde(dias_treino, data_ref)

    # Treino sem qualquer restrição de dia é considerado livre/disponível.
    return True


def whatsapp_numero(telefone):
    digitos = re.sub(r'\D', '', telefone or '')
    if len(digitos) in (10, 11):
        digitos = '55' + digitos
    return digitos


def excluir_treino_completo(treino_id):
    execucoes = query('SELECT id FROM treino_execucoes WHERE treino_id=?', (treino_id,))
    for execucao in execucoes:
        execute('DELETE FROM exercicio_execucoes WHERE execucao_id=?', (execucao['id'],))
    execute('DELETE FROM treino_execucoes WHERE treino_id=?', (treino_id,))
    execute('DELETE FROM exercicios WHERE treino_id=?', (treino_id,))
    execute('DELETE FROM treinos WHERE id=?', (treino_id,))

@app.template_filter('carga_exercicio')
def carga_exercicio(ex):
    tipo = (ex['tipo_carga'] or 'Livre / orientação') if 'tipo_carga' in ex.keys() else 'Livre / orientação'
    carga = (ex['carga'] or '').strip() if ex['carga'] is not None else ''
    if tipo == 'Por lado':
        esq = ex['carga_esquerda'] or 0
        dire = ex['carga_direita'] or 0
        barra = ex['peso_barra'] or 0
        total = ex['carga_total'] or (esq + dire + barra)
        detalhes = f'{esq:g} kg esquerdo + {dire:g} kg direito'
        if barra:
            detalhes += f' + barra {barra:g} kg'
        return f'{detalhes} = {total:g} kg total'
    if tipo == 'Por halter':
        if carga:
            total = ex['carga_total']
            return f'{carga} kg por halter' + (f' ({total:g} kg total)' if total else '')
        return 'Por halter'
    if tipo == 'Total':
        return f'{carga} kg total' if carga else 'Carga total não informada'
    if tipo in ('Peso corporal', 'Sem carga', 'Livre / orientação'):
        return tipo
    return f'{carga} kg — {tipo}' if carga else tipo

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
            'alunos': query("SELECT COUNT(*) c FROM alunos WHERE status='Ativo'", one=True)['c'],
            'pendentes': query("SELECT COUNT(*) c FROM mensalidades WHERE status IN ('Pendente','Aguardando confirmação','Vencido')", one=True)['c'],
            'receita': query("SELECT COALESCE(SUM(valor),0) s FROM mensalidades WHERE status='Pago'", one=True)['s'],
            'treinos': query('SELECT COUNT(*) c FROM treinos WHERE status=?', ('Enviado',), one=True)['c'],
            'online': query("SELECT COUNT(*) c FROM alunos WHERE modalidade IN ('Online','Híbrido')", one=True)['c'],
            'receita_prevista': query('SELECT COALESCE(SUM(valor),0) s FROM mensalidades', one=True)['s'],
        }
        mensalidades = query('SELECT m.*, a.nome aluno FROM mensalidades m JOIN alunos a ON a.id=m.aluno_id ORDER BY m.id DESC LIMIT 6')
        notifs = query('SELECT * FROM notificacoes ORDER BY id DESC LIMIT 5')
        meses = []
        hoje = date.today().replace(day=1)
        for deslocamento in range(5, -1, -1):
            ano = hoje.year
            mes = hoje.month - deslocamento
            while mes <= 0:
                mes += 12
                ano -= 1
            inicio = date(ano, mes, 1)
            fim = date(ano + 1, 1, 1) if mes == 12 else date(ano, mes + 1, 1)
            entradas = query('SELECT COUNT(*) c FROM alunos WHERE data_inicio>=? AND data_inicio<?', (inicio.isoformat(), fim.isoformat()), one=True)['c']
            saidas = query('SELECT COUNT(*) c FROM alunos WHERE data_cancelamento>=? AND data_cancelamento<?', (inicio.isoformat(), fim.isoformat()), one=True)['c']
            ativos = query("SELECT COUNT(*) c FROM alunos WHERE data_inicio<? AND (data_cancelamento IS NULL OR data_cancelamento='' OR data_cancelamento>=?)",
                           (fim.isoformat(), fim.isoformat()), one=True)['c']
            meses.append({'label': inicio.strftime('%m/%Y'), 'entradas': entradas, 'saidas': saidas, 'ativos': ativos})
        recebido = float(query("SELECT COALESCE(SUM(valor),0) s FROM mensalidades WHERE status='Pago'", one=True)['s'] or 0)
        pendente = float(query("SELECT COALESCE(SUM(valor),0) s FROM mensalidades WHERE status IN ('Pendente','Aguardando confirmação','Vencido','Recusado')", one=True)['s'] or 0)
        chart_alunos = {'labels':[m['label'] for m in meses], 'entradas':[m['entradas'] for m in meses], 'saidas':[m['saidas'] for m in meses], 'ativos':[m['ativos'] for m in meses]}
        chart_receita = {'recebido': recebido, 'pendente': pendente}
        return render_template('dashboard_admin.html', stats=stats, mensalidades=mensalidades, notifs=notifs, chart_alunos=chart_alunos, chart_receita=chart_receita)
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
        objetivos = [x.strip() for x in request.form.getlist('objetivos') if x.strip()]
        objetivo = ', '.join(objetivos) if objetivos else request.form.get('objetivo','').strip()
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
    return render_template('aluno_form.html', aluno=None, objetivos_padrao=OBJETIVOS_PADRAO)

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
        objetivos = [x.strip() for x in request.form.getlist('objetivos') if x.strip()]
        objetivo = ', '.join(objetivos) if objetivos else request.form.get('objetivo','').strip()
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
    return render_template('aluno_form.html', aluno=aluno, objetivos_padrao=OBJETIVOS_PADRAO)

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
    execucoes_raw = query('SELECT te.*, t.nome treino_nome FROM treino_execucoes te JOIN treinos t ON t.id=te.treino_id WHERE te.aluno_id=? ORDER BY te.id DESC', (id,))
    execucoes = []
    for item in execucoes_raw:
        registro = dict(item)
        registro['progresso'] = progresso_execucao(item['id'])
        registro['comentarios_exercicios'] = query('''
            SELECT ex.nome, ee.carga_real, ee.reps_real, ee.comentario, ee.concluido_em
            FROM exercicio_execucoes ee
            JOIN exercicios ex ON ex.id=ee.exercicio_id
            WHERE ee.execucao_id=? AND TRIM(COALESCE(ee.comentario,''))<>''
            ORDER BY ex.bloco, ex.ordem, ex.id
        ''', (item['id'],))
        execucoes.append(registro)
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

@app.route('/alunos/<int:id>/treinos/<int:treino_id>/remover', methods=['POST'])
@login_required
@admin_required
def aluno_treino_remover(id, treino_id):
    treino = query('SELECT * FROM treinos WHERE id=? AND aluno_id=?', (treino_id, id), one=True)
    if not treino:
        flash('Treino não encontrado para este aluno.', 'warning')
        return redirect(url_for('aluno_ficha', id=id, aba='treinos'))

    excluir_treino_completo(treino_id)
    flash('Treino retirado do aluno com sucesso.', 'success')
    return redirect(url_for('aluno_ficha', id=id, aba='treinos'))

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
    data_cancelamento = date.today().isoformat() if novo_status == 'Cancelado' else None
    execute('UPDATE alunos SET status=?, data_cancelamento=? WHERE id=?', (novo_status, data_cancelamento, id))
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

@app.route('/treinos/<int:id>/excluir', methods=['POST'])
@login_required
@admin_required
def excluir_treino(id):
    treino = query('SELECT * FROM treinos WHERE id=?', (id,), one=True)
    if not treino:
        flash('Treino não encontrado.', 'warning')
        return redirect(url_for('treinos'))
    nome = treino['nome']
    excluir_treino_completo(id)
    flash(f'Treino “{nome}” excluído definitivamente.', 'success')
    return redirect(url_for('treinos'))


@app.route('/acompanhamento')
@login_required
@admin_required
def acompanhamento():
    data_texto = request.args.get('data') or date.today().isoformat()
    try:
        data_ref = datetime.strptime(data_texto, '%Y-%m-%d').date()
    except ValueError:
        data_ref = date.today()
        data_texto = data_ref.isoformat()

    treinos_enviados = query('''
        SELECT t.*, a.nome aluno_nome, a.telefone aluno_telefone, a.objetivo aluno_objetivo
        FROM treinos t JOIN alunos a ON a.id=t.aluno_id
        WHERE t.status='Enviado' AND a.status='Ativo'
        ORDER BY a.nome, t.nome
    ''')

    # Execuções registradas na data também entram na movimentação, mesmo que o
    # treino tenha sido reprogramado depois. Assim os cards ficam coerentes com
    # o histórico operacional exibido na própria tela.
    execucoes_data = query('''
        SELECT te.*, t.nome treino_nome, t.status treino_status,
               a.nome aluno_nome, a.telefone aluno_telefone,
               a.objetivo aluno_objetivo, a.status aluno_status
        FROM treino_execucoes te
        JOIN treinos t ON t.id=te.treino_id
        JOIN alunos a ON a.id=te.aluno_id
        WHERE te.data_execucao=?
        ORDER BY a.nome, t.nome, te.id DESC
    ''', (data_texto,))

    execucao_por_treino = {}
    for ex in execucoes_data:
        execucao_por_treino.setdefault(ex['treino_id'], ex)

    # União dos treinos enviados com os treinos que tiveram execução na data.
    treinos_por_id = {t['id']: t for t in treinos_enviados}
    for ex in execucoes_data:
        if ex['treino_id'] not in treinos_por_id:
            treino = query('''
                SELECT t.*, a.nome aluno_nome, a.telefone aluno_telefone,
                       a.objetivo aluno_objetivo
                FROM treinos t JOIN alunos a ON a.id=t.aluno_id
                WHERE t.id=?
            ''', (ex['treino_id'],), one=True)
            if treino:
                treinos_por_id[treino['id']] = treino

    linhas = []
    for treino in treinos_por_id.values():
        execucao = execucao_por_treino.get(treino['id'])
        programado = treino_programado_no_dia(treino, data_ref)

        # Mostra os programados e também tudo o que realmente foi executado.
        if not programado and not execucao:
            continue

        if execucao:
            prog = progresso_execucao(execucao['id'])
            status = (execucao['status'] or 'Em andamento').strip()
            comentarios = query('''
                SELECT ex.nome, ee.comentario, ee.carga_real, ee.reps_real
                FROM exercicio_execucoes ee JOIN exercicios ex ON ex.id=ee.exercicio_id
                WHERE ee.execucao_id=? AND TRIM(COALESCE(ee.comentario,''))<>''
                ORDER BY ex.bloco, ex.ordem, ex.id
            ''', (execucao['id'],))
            feedback = execucao['feedback'] or ''
            horario = execucao['finalizado_em'] or execucao['iniciado_em'] or ''
        else:
            exercicios_hoje = exercicios_do_dia(treino['id'], data_ref)
            prog = {'done': 0, 'total': len(exercicios_hoje), 'pct': 0}
            status, comentarios, feedback, horario = 'Pendente', [], '', ''

        numero = whatsapp_numero(treino['aluno_telefone'])
        mensagem = quote_plus(
            f'Olá {treino["aluno_nome"]}! Vi que seu treino de hoje ainda está pendente. '
            'Vamos manter a constância! Estou acompanhando sua evolução. '
            'Bons treinos! Abreu 💪'
        )
        linhas.append({
            'treino': dict(treino),
            'execucao': dict(execucao) if execucao else None,
            'status': status,
            'progresso': prog,
            'comentarios': comentarios,
            'feedback': feedback,
            'horario': horario,
            'programado': programado,
            'whatsapp_url': f'https://wa.me/{numero}?text={mensagem}' if numero else None
        })

    prioridade = {'Em andamento': 0, 'Pendente': 1, 'Concluído': 2}
    linhas.sort(key=lambda l: (
        prioridade.get(l['status'], 3),
        l['treino']['aluno_nome'].lower(),
        l['treino']['nome'].lower()
    ))

    totais = {
        'programados': len(linhas),
        'concluidos': sum(1 for l in linhas if l['status'] == 'Concluído'),
        'andamento': sum(1 for l in linhas if l['status'] == 'Em andamento'),
        'pendentes': sum(1 for l in linhas if l['status'] == 'Pendente')
    }
    historico = query('''
        SELECT te.*, t.nome treino_nome, a.nome aluno_nome
        FROM treino_execucoes te
        JOIN treinos t ON t.id=te.treino_id
        JOIN alunos a ON a.id=te.aluno_id
        ORDER BY te.data_execucao DESC, te.id DESC LIMIT 100
    ''')
    return render_template(
        'acompanhamento.html', linhas=linhas, totais=totais,
        data_selecionada=data_texto, data_ref=data_ref, historico=historico
    )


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
            execute('''INSERT INTO exercicios(
                        treino_id,bloco,nome,grupo_muscular,series,repeticoes,carga,descanso,observacoes,ordem,dia_semana,
                        tipo_carga,carga_esquerda,carga_direita,peso_barra,carga_total,
                        aquecimento_series,aquecimento_repeticoes,aquecimento_carga,
                        reconhecimento_series,reconhecimento_repeticoes,reconhecimento_carga
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (new_id,ex['bloco'],ex['nome'],ex['grupo_muscular'],ex['series'],ex['repeticoes'],ex['carga'],ex['descanso'],ex['observacoes'],ex['ordem'],ex['dia_semana'],
                     ex['tipo_carga'],ex['carga_esquerda'],ex['carga_direita'],ex['peso_barra'],ex['carga_total'],
                     ex['aquecimento_series'],ex['aquecimento_repeticoes'],ex['aquecimento_carga'],
                     ex['reconhecimento_series'],ex['reconhecimento_repeticoes'],ex['reconhecimento_carga']))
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
    alunos_db = query('SELECT id,nome,objetivo,peso_atual,peso_inicial,altura_cadastro FROM alunos ORDER BY nome')
    alunos_rows = []
    for a in alunos_db:
        peso = a['peso_atual'] or a['peso_inicial']
        altura = a['altura_cadastro']
        imc = round(peso/(altura*altura), 1) if peso and altura else None
        alunos_rows.append({**dict(a), 'imc': imc, 'recomendacoes': recomendacoes_negocio(a['objetivo'], imc)})
    return render_template('treino_editar.html', treino=treino, exercicios=exs, alunos=alunos_rows,
                           catalogo=EXERCICIOS_CATALOGO, objetivos_padrao=OBJETIVOS_PADRAO)

@app.route('/treinos/<int:id>/exercicio', methods=['POST'])
@login_required
@admin_required
def exercicio_add(id):
    def num_or_none(name):
        value = (request.form.get(name) or '').strip().replace(',', '.')
        if not value:
            return None
        try:
            return float(value)
        except ValueError:
            return None

    tipo_carga = request.form.get('tipo_carga') or 'Livre / orientação'
    carga_principal = (request.form.get('carga') or '').strip()
    esquerda = num_or_none('carga_esquerda')
    direita = num_or_none('carga_direita')
    barra = num_or_none('peso_barra')
    total = num_or_none('carga_total')

    if tipo_carga == 'Por lado':
        total = (esquerda or 0) + (direita or 0) + (barra or 0)
    elif tipo_carga == 'Por halter':
        try:
            total = float(carga_principal.replace(',', '.')) * 2
        except (ValueError, AttributeError):
            total = None
    elif tipo_carga == 'Total':
        try:
            total = float(carga_principal.replace(',', '.'))
        except (ValueError, AttributeError):
            pass

    execute('''INSERT INTO exercicios(
                treino_id,bloco,nome,grupo_muscular,series,repeticoes,carga,descanso,observacoes,ordem,dia_semana,
                tipo_carga,carga_esquerda,carga_direita,peso_barra,carga_total,
                aquecimento_series,aquecimento_repeticoes,aquecimento_carga,
                reconhecimento_series,reconhecimento_repeticoes,reconhecimento_carga,catalogo_id,video_url
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (id, request.form.get('bloco') or 'A', request.form['nome'], request.form.get('grupo_muscular'),
             request.form.get('series'), request.form.get('repeticoes'), carga_principal,
             request.form.get('descanso'), request.form.get('observacoes'), parse_int(request.form.get('ordem')), request.form.get('dia_semana') or None,
             tipo_carga, esquerda, direita, barra, total,
             request.form.get('aquecimento_series'), request.form.get('aquecimento_repeticoes'), request.form.get('aquecimento_carga'),
             request.form.get('reconhecimento_series'), request.form.get('reconhecimento_repeticoes'), request.form.get('reconhecimento_carga'),
             request.form.get('catalogo_id') or request.form.get('nome'), request.form.get('video_url') or video_busca_url(request.form.get('nome',''))))
    flash('Exercício adicionado.', 'success')
    return redirect(url_for('treino_editar', id=id))

@app.route('/exercicio/<int:id>/editar', methods=['POST'])
@login_required
@admin_required
def exercicio_editar(id):
    ex = query('SELECT * FROM exercicios WHERE id=?', (id,), one=True)
    if not ex:
        flash('Exercício não encontrado.', 'warning')
        return redirect(url_for('treinos'))

    def num_or_none(name):
        value = (request.form.get(name) or '').strip().replace(',', '.')
        if not value:
            return None
        try:
            return float(value)
        except ValueError:
            return None

    tipo_carga = request.form.get('tipo_carga') or 'Livre / orientação'
    carga_principal = (request.form.get('carga') or '').strip()
    esquerda = num_or_none('carga_esquerda')
    direita = num_or_none('carga_direita')
    barra = num_or_none('peso_barra')
    total = num_or_none('carga_total')

    if tipo_carga == 'Por lado':
        total = (esquerda or 0) + (direita or 0) + (barra or 0)
    elif tipo_carga == 'Por halter':
        try:
            total = float(carga_principal.replace(',', '.')) * 2
        except (ValueError, AttributeError):
            total = None
    elif tipo_carga == 'Total':
        try:
            total = float(carga_principal.replace(',', '.'))
        except (ValueError, AttributeError):
            pass

    execute('''UPDATE exercicios SET
                bloco=?, nome=?, grupo_muscular=?, series=?, repeticoes=?, carga=?, descanso=?, observacoes=?, ordem=?, dia_semana=?,
                tipo_carga=?, carga_esquerda=?, carga_direita=?, peso_barra=?, carga_total=?,
                aquecimento_series=?, aquecimento_repeticoes=?, aquecimento_carga=?,
                reconhecimento_series=?, reconhecimento_repeticoes=?, reconhecimento_carga=?, catalogo_id=?, video_url=?
              WHERE id=?''',
            (request.form.get('bloco') or 'A', request.form['nome'], request.form.get('grupo_muscular'),
             request.form.get('series'), request.form.get('repeticoes'), carga_principal,
             request.form.get('descanso'), request.form.get('observacoes'), parse_int(request.form.get('ordem')), request.form.get('dia_semana') or None,
             tipo_carga, esquerda, direita, barra, total,
             request.form.get('aquecimento_series'), request.form.get('aquecimento_repeticoes'), request.form.get('aquecimento_carga'),
             request.form.get('reconhecimento_series'), request.form.get('reconhecimento_repeticoes'), request.form.get('reconhecimento_carga'),
             request.form.get('catalogo_id') or request.form.get('nome'), request.form.get('video_url') or video_busca_url(request.form.get('nome','')), id))
    flash('Exercício atualizado com sucesso.', 'success')
    return redirect(url_for('treino_editar', id=ex['treino_id']))

@app.route('/exercicio/<int:id>/remover', methods=['POST'])
@login_required
@admin_required
def exercicio_remover(id):
    ex = query('SELECT * FROM exercicios WHERE id=?', (id,), one=True)
    if not ex:
        flash('Exercício não encontrado.', 'warning')
        return redirect(url_for('treinos'))
    tid = ex['treino_id']
    execute('DELETE FROM exercicio_execucoes WHERE exercicio_id=?', (id,))
    execute('DELETE FROM exercicios WHERE id=?', (id,))
    flash('Exercício removido.', 'success')
    return redirect(url_for('treino_editar', id=tid))

@app.route('/treinos/<int:id>/enviar', methods=['POST'])
@login_required
@admin_required
def enviar_treino(id):
    treino = query('SELECT * FROM treinos WHERE id=?', (id,), one=True)
    if not treino:
        flash('Treino não encontrado.', 'danger')
        return redirect(url_for('treinos'))
    aluno_id = request.form.get('aluno_id') or treino['aluno_id']
    if not aluno_id:
        flash('Selecione um aluno antes de enviar o treino.', 'warning')
        return redirect(url_for('treino_editar', id=id))
    if treino['status'] == 'Modelo' or treino['aluno_id'] is None:
        novo_id = clone_treino_para_aluno(treino, int(aluno_id))
        flash('Modelo copiado e enviado ao aluno com sucesso. O modelo original foi preservado.', 'success')
        return redirect(url_for('treino_editar', id=novo_id))
    execute("UPDATE treinos SET aluno_id=?, status='Enviado', enviado_em=? WHERE id=?", (aluno_id, datetime.now().strftime('%d/%m/%Y %H:%M'), id))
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
        WHERE ex.treino_id=? AND ee.id IS NOT NULL
        ORDER BY COALESCE(ex.dia_semana,''), ex.bloco, ex.ordem, ex.id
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
    validar_arquivos_essenciais()
    with app.app_context():
        init_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)
