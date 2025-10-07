
from flask import Flask, render_template, request, redirect, session, url_for, flash
import os
from dotenv import load_dotenv
from flask_login import LoginManager, login_user, login_required, logout_user, current_user 
from datetime import timedelta
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer as Serializer


from models import Usuarios
from config import db # Importa o inicializador do banco de dados



from blueprints import usuarios_bp, home_bp, motoritas_bp, pais_bp, alunos_bp # Importa o blueprint de usuários
from utils import cadastro_ativo, perfis_permitidos # Importa o decorador cadastro_ativo
load_dotenv()

app = Flask(__name__)
# Instancia o gerenciador de autenticação do Flask-Login.
# Essa linha cria o objeto LoginManager, responsável por controlar o fluxo de login,
# logout, verificação de sessão e redirecionamento de usuários não autenticados.
logMan = LoginManager(app)
#O view redireciona para a rota que realiza o login evitando que usuario sem acesso receba a mensagem de não autorizado em uma página 401
logMan.login_view = "usuarios.login"
#Mensagem que aparecerá na pagina de login
logMan.login_message = "Você precisa estar logado para acessar esta página."
logMan.login_message_category = "warning"
# Define a duração da sessão padrão para 1 hora.
# Após esse tempo, o usuário será deslogado automaticamente e precisará fazer login novamente.
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=1)

CHAVE_SECRETA = os.getenv("CHAVESEGURA")
app.secret_key = CHAVE_SECRETA
s = Serializer(CHAVE_SECRETA)

#Banco de dados local para testes
# POSTGRES_URI = os.getenv("DATABASE_URL_LOCAL")

#Banco de dados hospedado no aiven
POSTGRES_URI = os.getenv("DATABASE_URL")
# Verificações básicas para garantir que as variáveis do DB foram carregadas
if not POSTGRES_URI:
    raise ValueError("DATABASE_URL não definida! Verifique o arquivo .env ou variáveis de ambiente")
    
app.config["SQLALCHEMY_DATABASE_URI"] = POSTGRES_URI
db.init_app(app)

# Registro do blueprints
app.register_blueprint(usuarios_bp)
app.register_blueprint(home_bp)
app.register_blueprint(motoritas_bp)
app.register_blueprint(pais_bp)
app.register_blueprint(alunos_bp)



#-----------------------------------------Funções--------------------------------------------------------#
#Metodo necessário para acessar o site sem o login realizado.
@logMan.user_loader #quando estamos logado o que fica guardado é o id
def user_loader(id):
    usuario = Usuarios.query.filter_by(id=id).first()
    return usuario


# Antes de cada requisição, define a sessão como permanente para aplicar a duração configurada
# Assim a sessão será renovada a cada requisição, mantendo o usuário logado enquanto ele estiver ativo.
@app.before_request
def refresh_session():
    session.permanent = True  

#-------------------------------------Endpoints---------------------------------------------#
#Rota da página inicial
@app.route('/')
def index():
    return render_template("index.html")

    

@app.route("/pontodigital")
@login_required
@cadastro_ativo
@perfis_permitidos(["Motorista", "Admin"])
def pontodigital():
    return render_template("pontodigital.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logout realizado com sucesso!", "info")
    return redirect(url_for("login"))

@app.route("/cadastro_usuarios", methods=["GET", "POST"])
def cadastro_usuarios():
    if request.method == "POST":
        nome = formatar_nome(request.form.get("nome", "").strip())
        email = request.form.get("email", "").lower().strip()
        usuario = request.form.get("usuario", "").lower().strip()
        senha = request.form.get("senha", "").strip()
        perfilAcesso = request.form.get("opcao", "")

        if not all([nome, email, usuario, senha, perfilAcesso]):
            flash("Todos os campos são obrigatórios.", "warning")
            return redirect(url_for("cadastro_usuarios"))

        if not verifica_email(email):
            flash("E-mail inválido.", "danger")
            return redirect(url_for("cadastro_usuarios"))

        if Usuarios.query.filter_by(usuario=usuario).first():
            flash("Usuário já existe!", "warning")
            return redirect(url_for("cadastro_usuarios"))

        hashed = bcrypt.hashpw(senha.encode('utf-8'), bcrypt.gensalt())
        novo = Usuarios(nome=nome, email=email, usuario=usuario, senha=hashed, perfilAcesso=perfilAcesso, confirmado=False)
        db.session.add(novo)
        db.session.commit()

        enviar_confirmacao(email, 'email-confirm', 'confirma_cadastro.html', 'confirm_email', "Confirmação de cadastro")
        flash("Cadastro realizado! Verifique seu e-mail.", "info")
        return redirect(url_for("cadastro_finalizar", email=email))

    return render_template("cadastro_usuarios.html")

@app.route('/cadastro_finalizar')
def cadastro_finalizar():
    return render_template("cadastro_finalizar.html", email=request.args.get("email"))

@app.route('/confirmar/<token>')
def confirm_email(token):
    try:
        email = s.loads(token, salt='email-confirm', max_age=1800)
        usuario = Usuarios.query.filter_by(email=email).first()
        if not usuario: flash("Usuário não encontrado.", "danger")
        else:
            usuario.confirmado = True
            db.session.commit()
            flash("E-mail confirmado!", "success")
        return redirect(url_for("login"))
    except (SignatureExpired, BadSignature):
        flash("Link inválido ou expirado.", "danger")
        return redirect(url_for("login"))

@app.route('/recuperar_senha', methods=["GET", "POST"])
def recuperar():
    if request.method == "POST":
        email = request.form.get("email", "").lower().strip()
        user = Usuarios.query.filter_by(email=email).first()
        if not user:
            flash("E-mail não encontrado.", "danger")
            return redirect(url_for("recuperar"))
        enviar_confirmacao(email, 'reset-password', 'email_senha.html', 'nova_senha', "Redefinir senha")
        flash("E-mail de redefinição enviado.", "info")
        return redirect(url_for("recuperar"))
    return render_template("recuperar_senha.html")

@app.route('/redefinir/<token>', methods=["GET", "POST"])
def nova_senha(token):
    try:
        email = s.loads(token, salt='reset-password', max_age=1800)
        usuario = Usuarios.query.filter_by(email=email).first()
        if not usuario: return redirect(url_for("login"))
        if request.method == "POST":
            senha = request.form.get("senha", "").strip()
            confirmar = request.form.get("confirmar_senha", "").strip()
            if senha != confirmar:
                flash("As senhas não coincidem.", "warning")
                return redirect(url_for("nova_senha", token=token))
            usuario.senha = bcrypt.hashpw(senha.encode('utf-8'), bcrypt.gensalt())
            db.session.commit()
            flash("Senha redefinida com sucesso!", "success")
            return redirect(url_for("login"))
        return render_template("nova_senha.html", token=token)
    except (SignatureExpired, BadSignature):
        flash("Link inválido ou expirado.", "danger")
        return redirect(url_for("login"))

@app.route("/home")
@login_required
def home():
    return render_template("home.html")



with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)

