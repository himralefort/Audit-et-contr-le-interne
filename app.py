import os
import socket
from datetime import datetime, timedelta, timezone
from PIL import Image as PILImage, ImageDraw, ImageFont
from sqlalchemy import event
import re
from functools import wraps
from reportlab.lib.pagesizes import letter, A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.pdfgen import canvas
from io import BytesIO
from math import atan2, cos, sin, pi  # <-- AJOUTEZ CETTE LIGNE
from reportlab.graphics.shapes import Drawing, Line, Rect, Circle, Polygon, String
from reportlab.graphics import renderPDF
from reportlab.lib.colors import HexColor
from reportlab.graphics.charts.textlabels import Label


import tempfile
import uuid
# Au début du fichier utils.py, ajoutez :
from sqlalchemy import and_, or_, not_
# ========================
# IMPORTS FLASK
# ========================
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session, send_file, Response, make_response, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_wtf.csrf import CSRFProtect
from flask_migrate import Migrate
from werkzeug.utils import secure_filename
from markupsafe import escape, Markup
import re
from unicodedata import normalize
# ========================
# IMPORTS CONFIG ET MODÈLES
# ========================
from config import Config

# CORRECTION DES IMPORTS DANS VOTRE FICHIER PRINCIPAL
from models import (
    db, User, Direction, Service, Cartographie, Risque, EvaluationRisque,
    KRI, MesureKRI, Processus, EtapeProcessus, SousEtapeProcessus, LienProcessus,
    ZoneRisqueProcessus, ControleProcessus, VeilleReglementaire, ActionConformite,
    Audit, Constatation, Recommandation, PlanAction, EtapePlanAction, HistoriqueModification,
    Alerte, ZoneRisqueOrganigramme, PointDecision, LigneOrganisation, TitreOrganisation,
    ConfigurationAudit, TemplateConstatation, TemplateRecommandation,
    ProcessusActivite, ElementLogigramme, LienLogigramme, VeilleDocument, ParametreEvaluation,
    GuideEvaluation, JournalActivite, PermissionTemplate, SystemLog, Notification,
    ConfigurationChampRisque, ConfigurationListeDeroulante, ChampPersonnaliseRisque, 
    FichierRisque, FichierKRI,
    # NOUVEAUX MODÈLES POUR LES FONCTIONNALITÉS AUDIT
    AuditRisque, SousAction, JournalAudit, HistoriqueRecommandation, MatriceMaturite,
    # NOUVEAUX MODÈLES POUR LES QUESTIONNAIRES
    Questionnaire, QuestionnaireCategorie, Question, OptionQuestion, ConditionQuestion,
    ReponseQuestionnaire, ReponseQuestion, ReponseOption, CampagneEvaluation
)

from forms import (
    LoginForm, UserForm, DirectionForm, ServiceForm, CartographieForm, RisqueForm,
    EvaluationForm, KRIForm, ProcessusForm, VeilleReglementaireForm, ActionConformiteForm, 
    EtapeProcessusForm,
    # FORMULAIRES AUDIT SIMPLIFIÉS POUR COMPATIBILITÉ
    SimpleAuditForm as AuditForm,
    SimpleRecommandationForm as RecommandationForm,
    SimplePlanActionForm as PlanActionForm,
    SimpleConstatationForm as ConstatationForm,
    EtapePlanActionForm,
    ArchiveRisqueForm, SousEtapeForm, ZoneRisqueForm, ControleForm,
    ConfigurationAuditForm, TemplateConstatationForm, LogigrammeForm,
    DocumentVeilleForm, ConfigurationChampForm, ConfigurationListeForm, UploadFichierForm,
    # NOUVEAUX FORMULAIRES POUR LES FONCTIONNALITÉS AUDIT
    EditAuditForm, ArchiveAuditForm, EditConstatationForm, EditRecommandationForm,
    SousActionForm, EditPlanActionForm, AssociationRisquesForm, MatriceMaturiteForm,
    CommentaireForm, NotificationPreferencesForm, ExportRapportForm,
    AnalyseIAForm, ChecklistAuditForm,
    # NOUVEAUX FORMULAIRES POUR LES QUESTIONNAIRES
    QuestionnaireForm, CategorieQuestionnaireForm, QuestionForm, 
    OptionQuestionForm, ConditionQuestionForm, ImportQuestionnaireForm, ExportQuestionnaireForm
)


from forms_evaluation import EvaluationTriPhaseForm
from forms_admin import (
    NouvelUtilisateurForm, EditerUtilisateurForm, PermissionTemplateForm
)

# ========================
# IMPORTS UTILS SÉCURISÉS
# ========================
try:
    from utils import (
        calculer_niveau_risque,
        generer_matrice_risques,
        generer_tableau_bordeaux,
        calculer_tendance_kri,
        generer_rapport_conformite,
        declencher_mise_a_jour_risque,
        synchroniser_cartographie_apres_action,
        recalculer_indicateurs_cartographie,
        generer_matrice_risque_specifique,
        generer_alerte_creation_risque,
        generer_alerte_evaluation_risque,
        notifier_archivage_risque,
        generer_rapport_archivage,
        generer_rapport_suppression,
        historiser_modifications_risque,
        mettre_a_jour_references_croisees,
        nettoyer_donnees_orphelines,
        invalider_cache_cartographie,
        synchroniser_matrices_apres_evaluation_triphase,
        invalider_cache_matrices,
        GestionnaireParametrage
    )
except ImportError as e:
    print(f"⚠️ Erreur d'import des utils: {e}")
    # Fonctions de secours pour éviter les NameError
    def calculer_niveau_risque(*args, **kwargs): return 'Faible', 'green', 0
    def generer_matrice_risques(*args, **kwargs): return ""
    def generer_tableau_bordeaux(*args, **kwargs): return {}
    def calculer_tendance_kri(*args, **kwargs): return 'stable'
    def generer_rapport_conformite(*args, **kwargs): return {}
    def declencher_mise_a_jour_risque(*args, **kwargs): print("🔔 Fonction indisponible")
    def synchroniser_cartographie_apres_action(*args, **kwargs): print("🔄 Fonction indisponible")
    def recalculer_indicateurs_cartographie(*args, **kwargs): print("📊 Fonction indisponible")
    generer_matrice_risque_specifique = None
    def generer_alerte_creation_risque(*args, **kwargs): print("📢 Fonction indisponible")
    def generer_alerte_evaluation_risque(*args, **kwargs): print("📢 Fonction indisponible")
    def notifier_archivage_risque(*args, **kwargs): print("📢 Fonction indisponible")
    def generer_rapport_archivage(*args, **kwargs): print("📋 Fonction indisponible")
    def generer_rapport_suppression(*args, **kwargs): print("🗑️ Fonction indisponible")
    def historiser_modifications_risque(*args, **kwargs): print("📝 Fonction indisponible")
    def mettre_a_jour_references_croisees(*args, **kwargs): print("🔗 Fonction indisponible")
    def nettoyer_donnees_orphelines(*args, **kwargs): print("🧹 Fonction indisponible")
    def invalider_cache_cartographie(*args, **kwargs): print("🗑️ Fonction indisponible")
    def synchroniser_matrices_apres_evaluation_triphase(*args, **kwargs): print("🔄 Fonction indisponible")
    def invalider_cache_matrices(*args, **kwargs): print("🗑️ Fonction indisponible")
    
    # Classe de secours pour le paramétrage
    class GestionnaireParametrage:
        @staticmethod
        def generer_formulaire_risque(risque_id=None):
            from forms import RisqueForm
            return RisqueForm()
        @staticmethod
        def sauvegarder_champs_personnalises(risque_id, form_data):
            print("⚠️ Fonction de paramétrage indisponible")
            return False
        @staticmethod
        def generer_liste_deroulante_options(nom_liste):
            return []
        @staticmethod
        def televerser_fichier(risque_id, fichier, categorie='document', description=''):
            return None
        @staticmethod
        def get_config_fichiers():
            return {}
        @staticmethod
        def synchroniser_configuration_champ(champ):
            print("⚠️ Synchronisation indisponible")
        @staticmethod
        def synchroniser_modification_champ(champ):
            print("⚠️ Synchronisation indisponible")

# ========================
# DÉFINITION DES FILTRES JINJA2 (fonctions seulement)
# ========================

def nl2br(value):
    """Convertit les retours à la ligne en balises <br> (version sécurisée)."""
    if value is None:
        return ''
    
    # Échapper le HTML d'abord
    escaped = escape(str(value))
    
    # Remplacer les retours à la ligne
    result = escaped.replace('\n', '<br>\n')
    
    # Retourner comme Markup pour éviter le double échappement
    return Markup(result)




def get_file_size(filepath):
    """Retourne la taille d'un fichier formatée"""
    try:
        if os.path.exists(filepath):
            size = os.path.getsize(filepath)
            if size < 1024:
                return f"{size} B"
            elif size < 1024 * 1024:
                return f"{size/1024:.1f} KB"
            else:
                return f"{size/(1024*1024):.1f} MB"
        return "N/A"
    except:
        return "N/A"
    
def safe_nl2br(value):
    """Convertit les retours à la ligne en balises <br> sans échappement HTML."""
    if value is None:
        return ''
    
    result = str(value).replace('\n', '<br>\n')
    return Markup(result)

def truncate(text, length=100, end='...'):
    """Tronque le texte."""
    if not text:
        return ''
    if len(text) <= length:
        return text
    return text[:length - len(end)] + end

def format_date(value, format='%d/%m/%Y'):
    """Formate une date."""
    if not value:
        return ''
    return value.strftime(format)

def format_datetime(value, format='%d/%m/%Y %H:%M'):
    """Formate une date et heure."""
    if not value:
        return ''
    return value.strftime(format)

def yes_no(value):
    """Convertit un booléen en Oui/Non."""
    return 'Oui' if value else 'Non'

def join_list(value, separator=', '):
    """Join a list into a string."""
    if not value:
        return ''
    if isinstance(value, list):
        return separator.join(str(item) for item in value)
    return str(value)

# ========================
# CRÉATION DE L'APPLICATION FLASK (UNE SEULE FOIS)
# ========================

app = Flask(__name__)
app.config.from_object(Config)

# ========================
# ENREGISTREMENT DES FILTRES
# ========================

app.jinja_env.filters['nl2br'] = nl2br
app.jinja_env.filters['safe_nl2br'] = safe_nl2br
app.jinja_env.filters['truncate'] = truncate
app.jinja_env.filters['format_date'] = format_date
app.jinja_env.filters['format_datetime'] = format_datetime
app.jinja_env.filters['yes_no'] = yes_no
app.jinja_env.filters['join_list'] = join_list

print("✅ Filtres Jinja2 initialisés")

# ========================
# CONFIGURATION DES UPLOADS
# ========================

app.config['UPLOAD_FOLDER'] = 'uploads'  # Dossier principal pour tous les uploads
app.config['UPLOAD_FOLDER_VEILLE'] = 'static/uploads/veille'
app.config['UPLOAD_FOLDER_RISQUES'] = 'uploads/risques'
app.config['ALLOWED_EXTENSIONS'] = {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'jpg', 'png', 'jpeg'}
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Créer les dossiers d'upload s'ils n'existent pas
upload_folders = [
    app.config['UPLOAD_FOLDER'],
    app.config['UPLOAD_FOLDER_VEILLE'],
    app.config['UPLOAD_FOLDER_RISQUES']
]

for folder in upload_folders:
    if not os.path.exists(folder):
        os.makedirs(folder, exist_ok=True)
        print(f"✅ Dossier créé: {folder}")

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def slugify(value):
    """
    Convertit une chaîne en slug (pour les URLs)
    Exemple: "Hello World 2024!" devient "hello-world-2024"
    """
    if not value:
        return ''
    
    # Normaliser les caractères Unicode
    value = normalize('NFKD', str(value)).encode('ascii', 'ignore').decode('ascii')
    
    # Convertir en minuscules
    value = value.lower()
    
    # Remplacer les caractères non alphanumériques par des tirets
    value = re.sub(r'[^\w\s-]', '', value)
    value = re.sub(r'[-\s]+', '-', value)
    
    # Supprimer les tirets en début et fin
    value = value.strip('-')
    
    return value

# Ajouter le filtre à l'environnement Jinja2
app.jinja_env.filters['slugify'] = slugify


# ========================
# INITIALISATION DES EXTENSIONS
# ========================

# Initialiser les extensions UNE SEULE FOIS
db.init_app(app)
csrf = CSRFProtect(app)
migrate = Migrate(app, db)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Veuillez vous connecter pour accéder à cette page.'

@login_manager.user_loader
def load_user(user_id):
    """Charge l'utilisateur avec la syntaxe SQLAlchemy 2.0"""
    try:
        # Utiliser db.session.get() au lieu de User.query.get()
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None
    except Exception:
        return None


# Configuration
UPLOAD_FOLDER = 'static/uploads/audits'
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png', 'txt'}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@event.listens_for(Recommandation, 'before_insert')
def generate_reference_before_insert(mapper, connection, target):
    """Génère automatiquement une référence pour les recommandations"""
    if not target.reference:
        print(f"🔄 Génération automatique de référence pour recommandation (audit_id: {target.audit_id})")
        
        # Récupérer l'audit
        from models import Audit  # Import local pour éviter les imports circulaires
        audit = Audit.query.get(target.audit_id)
        
        if not audit:
            print("❌ Audit non trouvé, utilisation de référence temporaire")
            target.reference = f"REC-TEMP-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
            return
        
        # Utiliser la référence de l'audit ou créer une référence de secours
        audit_ref = audit.reference if audit.reference else f"AUD-{target.audit_id:04d}"
        
        # Compter les recommandations existantes pour cet audit
        count = Recommandation.query.filter_by(audit_id=target.audit_id).count()
        next_num = count + 1
        
        # Générer la référence
        target.reference = f"REC-{audit_ref}-{next_num:03d}"
        print(f"✅ Référence générée: {target.reference}")


def permission_required(permission):
    """Décorateur pour vérifier les permissions"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Si l'utilisateur n'est pas connecté
            if not current_user.is_authenticated:
                flash('Veuillez vous connecter pour accéder à cette page.', 'warning')
                return redirect(url_for('login'))
            
            # Logique simplifiée de permission
            # Vous pouvez adapter selon vos besoins
            if hasattr(current_user, 'role'):
                # Autoriser les administrateurs et managers
                if current_user.role in ['admin', 'manager', 'auditeur']:
                    return f(*args, **kwargs)
            
            # Si pas de permission
            flash('Vous n\'avez pas les permissions nécessaires.', 'danger')
            return redirect(url_for('index'))
        return decorated_function
    return decorator

# ========================
# FONCTION CONFIG INITIALES
# ========================

def config_initiales():
    """Crée des configurations initiales pour le paramétrage"""
    try:
        # Vérifier si des configurations existent déjà
        if ConfigurationChampRisque.query.count() == 0:
            # Champs de base pour les risques
            champs_base = [
                ConfigurationChampRisque(
                    nom_technique='priorite',
                    nom_affichage='Priorité',
                    type_champ='select',
                    est_obligatoire=False,
                    est_actif=True,
                    ordre_affichage=10,
                    section='general',
                    aide_texte='Priorité de traitement du risque',
                    valeurs_possibles=['Basse', 'Moyenne', 'Haute', 'Critique']
                ),
                ConfigurationChampRisque(
                    nom_technique='cout_estime',
                    nom_affichage='Coût estimé',
                    type_champ='texte',
                    est_obligatoire=False,
                    est_actif=True,
                    ordre_affichage=20,
                    section='general',
                    aide_texte='Coût financier estimé du risque',
                    regex_validation='^\d+(\.\d{1,2})?$'
                ),
                ConfigurationChampRisque(
                    nom_technique='date_echeance',
                    nom_affichage='Date d\'échéance',
                    type_champ='date',
                    est_obligatoire=False,
                    est_actif=True,
                    ordre_affichage=30,
                    section='general',
                    aide_texte='Date limite pour la gestion du risque'
                )
            ]
            
            for champ in champs_base:
                db.session.add(champ)
            
            # Listes déroulantes de base
            listes_base = [
                ConfigurationListeDeroulante(
                    nom_technique='categories_risque',
                    nom_affichage='Catégories de risque',
                    est_multiple=False,
                    valeurs=[
                        {'valeur': 'operationnel', 'label': 'Opérationnel'},
                        {'valeur': 'financier', 'label': 'Financier'},
                        {'valeur': 'juridique', 'label': 'Juridique'},
                        {'valeur': 'compliance', 'label': 'Compliance'},
                        {'valeur': 'reputation', 'label': 'Répuration'},
                        {'valeur': 'strategique', 'label': 'Stratégique'},
                        {'valeur': 'technologique', 'label': 'Technologique'},
                        {'valeur': 'humain', 'label': 'Ressources Humaines'},
                        {'valeur': 'environnemental', 'label': 'Environnemental'}
                    ],
                    est_actif=True
                ),
                ConfigurationListeDeroulante(
                    nom_technique='types_risque',
                    nom_affichage='Types de risque',
                    est_multiple=False,
                    valeurs=[
                        {'valeur': 'inne', 'label': 'Inné'},
                        {'valeur': 'residuel', 'label': 'Résiduel'},
                        {'valeur': 'speculatif', 'label': 'Spéculatif'}
                    ],
                    est_actif=True
                )
            ]
            
            for liste in listes_base:
                db.session.add(liste)
            
            db.session.commit()
            print("✅ Configurations initiales créées")
    
    except Exception as e:
        db.session.rollback()
        print(f"⚠️ Erreur création configurations initiales: {e}")

# ========================
# CREATION DES TABLES / ADMIN
# ========================

with app.app_context():
    try:
        db.create_all()
        print("✅ Tables créées ou déjà existantes")
        
        # Vérifier si l'admin existe
        try:
            result = User.query.count()
            if result == 0:
                admin = User(
                    username='admin',
                    email='admin@entreprise.com',
                    role='admin',
                    department='Direction Générale',
                    is_active=True
                )
                admin.set_password('admin123')
                db.session.add(admin)
                
                # Ajouter des configurations par défaut
                try:
                    config_initiales()
                except Exception as e:
                    print(f"⚠️ Erreur lors de la création des configurations: {e}")
                
                db.session.commit()
                print("✅ Admin par défaut créé: admin / admin123")
                print("⚠️ Mot de passe: admin123")
            else:
                print(f"✅ {result} utilisateur(s) existent déjà")
                # Vérifier l'admin existant
                admin = User.query.filter_by(username='admin').first()
                if admin:
                    print(f"✅ Admin existant: {admin.username}")
                    print(f"✅ Admin active: {admin.is_active}")
                    # Si le mot de passe semble incorrect, le réinitialiser
                    if not admin.check_password('admin123'):
                        print("🔄 Réinitialisation du mot de passe admin...")
                        admin.set_password('admin123')
                        db.session.commit()
                        print("✅ Mot de passe admin réinitialisé à 'admin123'")
        except Exception as e:
            print(f"⚠️ Erreur lors de la vérification des utilisateurs: {e}")
            # Créer l'admin de toute façon
            admin = User(
                username='admin',
                email='admin@entreprise.com',
                role='admin',
                department='Direction Générale',
                is_active=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            try:
                config_initiales()
            except Exception as inner_e:
                print(f"⚠️ Erreur lors de la création des configurations: {inner_e}")
            db.session.commit()
            print("✅ Admin créé (mode de secours)")
            print("⚠️ Mot de passe: admin123")
            
    except Exception as e:
        print(f"❌ Erreur lors de l'initialisation de la base de données: {e}")



# ========================
# FONCTIONS UTILITAIRES POUR AUDIT
# ========================

def historiser_action_audit(audit_id, action_type, user_id, donnees=None):
    """Historiser les actions sur les audits"""
    try:
        historique = HistoriqueModification(
            entite_type='audit',
            entite_id=audit_id,
            utilisateur_id=user_id,
            modifications={
                'action': action_type,
                'donnees': donnees or {},
                'timestamp': datetime.utcnow().isoformat()
            },
            date_modification=datetime.utcnow()
        )
        
        db.session.add(historique)
        db.session.commit()
        print(f"📝 Action audit historisée: {action_type} pour audit {audit_id}")
        
    except Exception as e:
        print(f"❌ Erreur historisation action audit: {str(e)}")
        db.session.rollback()



def journaliser_action_audit(audit_id, action_type, user_id, details=None):
    """Journaliser les actions sur les audits"""
    try:
        journal = JournalAudit(
            audit_id=audit_id,
            action=action_type,
            details=details or {},
            utilisateur_id=user_id,
            signature=current_user.username if current_user.is_authenticated else 'System'
        )
        
        db.session.add(journal)
        db.session.commit()
        
        # Mettre à jour la date de modification de l'audit
        audit = Audit.query.get(audit_id)
        if audit:
            audit.updated_at = datetime.utcnow()
            db.session.commit()
        
    except Exception as e:
        print(f"❌ Erreur journalisation: {str(e)}")
        db.session.rollback()

def creer_notification(type_notification, titre, message, destinataire_id, entite_type=None, entite_id=None):
    """Créer une notification"""
    try:
        notification = Notification(
            type_notification=type_notification,
            titre=titre,
            message=message,
            destinataire_id=destinataire_id,
            entite_type=entite_type,
            entite_id=entite_id
        )
        
        db.session.add(notification)
        db.session.commit()
        
        print(f"📢 Notification créée: {titre} pour utilisateur {destinataire_id}")
        
    except Exception as e:
        print(f"❌ Erreur création notification: {str(e)}")
        db.session.rollback()

@app.route('/logigramme/<int:activite_id>/export-pdf')
@login_required
def export_logigramme_pdf(activite_id):
    """Exporter le logigramme en PDF"""
    try:
        print(f"📥 Début export PDF pour activite_id: {activite_id}")
        
        # Récupérer l'activité
        activite = ProcessusActivite.query.filter_by(
            id=activite_id, 
            created_by=current_user.id
        ).first_or_404()
        
        print(f"✅ Activité trouvée: {activite.nom}")
        
        # Récupérer les éléments
        elements = ElementLogigramme.query.filter_by(activite_id=activite_id).all()
        print(f"📊 Éléments trouvés: {len(elements)}")
        
        # Récupérer les liens
        liens = LienLogigramme.query.filter_by(activite_id=activite_id).all()
        print(f"🔗 Liens trouvés: {len(liens)}")
        
        # Créer le PDF
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4))
        story = []
        
        # Styles
        styles = getSampleStyleSheet()
        
        # Titre
        story.append(Paragraph(f"<b>LOGIGRAMME - {activite.nom}</b>", 
                             ParagraphStyle('Title', parent=styles['Heading1'], fontSize=18, alignment=1)))
        story.append(Spacer(1, 20))
        
        # Informations
        info_data = [
            ['Nom:', activite.nom],
            ['Description:', activite.description or 'Non spécifiée'],
            ['Date:', datetime.now().strftime('%d/%m/%Y %H:%M:%S')],
            ['Éléments:', str(len(elements))],
            ['Connexions:', str(len(liens))]
        ]
        
        info_table = Table(info_data, colWidths=[3*cm, 10*cm])
        info_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('PADDING', (0, 0), (-1, -1), 6)
        ]))
        
        story.append(info_table)
        story.append(Spacer(1, 20))
        
        # Table des éléments
        if elements:
            story.append(Paragraph("<b>ÉLÉMENTS DU LOGIGRAMME</b>", styles['Heading2']))
            
            elements_data = [['Type', 'Libellé', 'Description', 'Position']]
            for element in elements:
                elements_data.append([
                    element.type_element.capitalize(),
                    element.libelle,
                    element.description or '',
                    f"({element.position_x}, {element.position_y})"
                ])
            
            elements_table = Table(elements_data, colWidths=[3*cm, 5*cm, 6*cm, 3*cm])
            elements_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3b82f6')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8fafc'))
            ]))
            
            story.append(elements_table)
            story.append(Spacer(1, 20))
        
        # Table des liens
        if liens:
            story.append(Paragraph("<b>CONNEXIONS ENTRE ÉLÉMENTS</b>", styles['Heading2']))
            
            liens_data = [['Source', 'Cible', 'Type']]
            for lien in liens:
                source = next((e.libelle for e in elements if e.id == lien.element_source_id), f"ID:{lien.element_source_id}")
                cible = next((e.libelle for e in elements if e.id == lien.element_cible_id), f"ID:{lien.element_cible_id}")
                lien_type = 'Normal'
                if lien.style and isinstance(lien.style, dict):
                    lien_type = lien.style.get('type', 'normal').capitalize()
                
                liens_data.append([
                    source[:30] + '...' if len(source) > 30 else source,
                    cible[:30] + '...' if len(cible) > 30 else cible,
                    lien_type
                ])
            
            liens_table = Table(liens_data, colWidths=[6*cm, 6*cm, 3*cm])
            liens_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#10b981')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fdf4'))
            ]))
            
            story.append(liens_table)
        
        # Légende
        story.append(Spacer(1, 20))
        story.append(Paragraph("<b>LÉGENDE</b>", styles['Heading2']))
        
        legende_data = [
            ['Début', 'Point de départ du processus'],
            ['Action', 'Activité à réaliser'],
            ['Contrôle', 'Point de décision ou validation'],
            ['Risque', 'Risque identifié'],
            ['Fin', 'Point de fin du processus'],
            ['Organisation', 'Séparation organisationnelle']
        ]
        
        legende_table = Table(legende_data, colWidths=[3*cm, 12*cm])
        legende_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
            ('PADDING', (0, 0), (-1, -1), 4)
        ]))
        
        story.append(legende_table)
        
        # Pied de page
        story.append(Spacer(1, 30))
        story.append(Paragraph(
            f"<i>Document généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}</i>",
            ParagraphStyle('Footer', fontSize=8, textColor=colors.grey, alignment=1)
        ))
        
        # Générer le PDF
        doc.build(story)
        buffer.seek(0)
        
        print(f"✅ PDF généré avec succès, taille: {len(buffer.getvalue())} bytes")
        
        # Envoyer le fichier
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"logigramme_{activite.nom}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            mimetype='application/pdf'
        )
        
    except Exception as e:
        print(f"❌ Erreur lors de l'export PDF: {str(e)}")
        import traceback
        traceback.print_exc()
        return f"Erreur lors de l'export: {str(e)}", 500
# ========================
# FONCTIONS D'AUTOMATISATION
# ========================

def automatiser_statuts_audits():
    """Automatise les mises à jour de statut des audits"""
    print("🤖 Démarrage de l'automatisation des statuts d'audit...")
    with app.app_context():
        audits = Audit.query.filter_by(is_archived=False).all()
        
        for audit in audits:
            try:
                # Vérifier si toutes les constatations sont clôturées
                constatations_non_closes = Constatation.query.filter_by(
                    audit_id=audit.id,
                    is_archived=False
                ).filter(Constatation.statut != 'clos').count()
                
                total_constatations = Constatation.query.filter_by(
                    audit_id=audit.id,
                    is_archived=False
                ).count()
                
                # Si toutes les constatations sont clôturées, clore l'audit
                if total_constatations > 0 and constatations_non_closes == 0:
                    if audit.statut != 'clos':
                        audit.statut = 'clos'
                        audit.sous_statut = 'cloture'
                        print(f"✅ Audit {audit.reference} automatiquement clos")
                        
                        # Notifier le responsable
                        if audit.responsable_id:
                            creer_notification(
                                type_notification='audit_clos',
                                titre=f"Audit {audit.reference} clos",
                                message=f"L'audit {audit.reference} a été automatiquement clos car toutes les constatations sont traitées.",
                                destinataire_id=audit.responsable_id,
                                entite_type='audit',
                                entite_id=audit.id
                            )
                
                # Mettre à jour le sous-statut en fonction de l'avancement
                if audit.statut != 'clos' and audit.statut != 'archive':
                    if audit.progression_globale < 25:
                        audit.sous_statut = 'planification'
                    elif audit.progression_globale < 50:
                        audit.sous_statut = 'collecte'
                    elif audit.progression_globale < 75:
                        audit.sous_statut = 'analyse'
                    elif audit.progression_globale < 90:
                        audit.sous_statut = 'redaction'
                    elif audit.progression_globale < 100:
                        audit.sous_statut = 'validation'
                
                # Mettre à jour la date de modification
                audit.updated_at = datetime.utcnow()
                db.session.commit()
                
            except Exception as e:
                print(f"❌ Erreur sur audit {audit.reference}: {e}")
                db.session.rollback()

def verifier_echeances_et_alertes():
    """Vérifie les échéances et génère des alertes"""
    print("🔔 Vérification des échéances et alertes...")
    with app.app_context():
        aujourdhui = datetime.utcnow().date()
        
        # Vérifier les recommandations
        recommandations = Recommandation.query.filter_by(is_archived=False).all()
        
        for recommandation in recommandations:
            try:
                # Alerte échéance proche (7 jours)
                if recommandation.date_echeance:
                    jours_restants = (recommandation.date_echeance - aujourdhui).days
                    
                    if 0 < jours_restants <= 7 and recommandation.statut != 'termine':
                        # Vérifier si une alerte existe déjà
                        existing_alert = Notification.query.filter_by(
                            type_notification='echeance_proche',
                            entite_id=recommandation.id,
                            est_lue=False
                        ).first()
                        
                        if not existing_alert:
                            creer_notification(
                                type_notification='echeance_proche',
                                titre=f"Échéance proche pour recommandation",
                                message=f"La recommandation arrive à échéance dans {jours_restants} jours",
                                destinataire_id=recommandation.responsable_id or recommandation.audit.responsable_id,
                                entite_type='recommandation',
                                entite_id=recommandation.id
                            )
                    
                    # Alerte retard
                    elif jours_restants < 0 and recommandation.statut != 'termine':
                        recommandation.statut = 'retarde'
                        
                        existing_alert = Notification.query.filter_by(
                            type_notification='retard',
                            entite_id=recommandation.id,
                            est_lue=False
                        ).first()
                        
                        if not existing_alert:
                            creer_notification(
                                type_notification='retard',
                                titre=f"Retard sur recommandation",
                                message=f"La recommandation est en retard de {abs(jours_restants)} jours",
                                destinataire_id=recommandation.responsable_id or recommandation.audit.responsable_id,
                                entite_type='recommandation',
                                entite_id=recommandation.id
                            )
                
                db.session.commit()
                
            except Exception as e:
                print(f"❌ Erreur sur recommandation {recommandation.id}: {e}")
                db.session.rollback()
        
        # Vérifier les plans d'action
        plans = PlanAction.query.filter_by(is_archived=False).all()
        
        for plan in plans:
            try:
                if plan.date_fin_prevue:
                    jours_restants = (plan.date_fin_prevue - aujourdhui).days
                    
                    # Alerte 7 jours avant échéance
                    if 0 < jours_restants <= 7 and plan.statut not in ['termine', 'suspendu']:
                        existing_alert = Notification.query.filter_by(
                            type_notification='echeance_proche',
                            entite_id=plan.id,
                            est_lue=False
                        ).first()
                        
                        if not existing_alert:
                            creer_notification(
                                type_notification='echeance_proche',
                                titre=f"Échéance proche pour le plan {plan.nom}",
                                message=f"Le plan {plan.nom} arrive à échéance dans {jours_restants} jours",
                                destinataire_id=plan.responsable_id or plan.audit.responsable_id,
                                entite_type='plan_action',
                                entite_id=plan.id
                            )
                    
                    # Alerte retard
                    elif jours_restants < 0 and plan.statut not in ['termine', 'suspendu']:
                        plan.statut = 'retarde'
                        
                        existing_alert = Notification.query.filter_by(
                            type_notification='retard',
                            entite_id=plan.id,
                            est_lue=False
                        ).first()
                        
                        if not existing_alert:
                            creer_notification(
                                type_notification='retard',
                                titre=f"Retard sur le plan {plan.nom}",
                                message=f"Le plan {plan.nom} est en retard de {abs(jours_restants)} jours",
                                destinataire_id=plan.responsable_id or plan.audit.responsable_id,
                                entite_type='plan_action',
                                entite_id=plan.id
                            )
                
                # Si toutes les sous-actions sont terminées, terminer le plan
                if plan.sous_actions:
                    toutes_terminees = all(s.pourcentage_realisation == 100 for s in plan.sous_actions)
                    if toutes_terminees and plan.statut != 'termine':
                        plan.statut = 'termine'
                        plan.date_fin_reelle = datetime.utcnow().date()
                        plan.pourcentage_realisation = 100
                        
                        # Notifier
                        creer_notification(
                            type_notification='plan_termine',
                            titre=f"Plan d'action terminé: {plan.nom}",
                            message=f"Le plan d'action '{plan.nom}' a été automatiquement marqué comme terminé car toutes les sous-actions sont complètes.",
                            destinataire_id=plan.responsable_id or plan.audit.responsable_id,
                            entite_type='plan_action',
                            entite_id=plan.id
                        )
                
                db.session.commit()
                
            except Exception as e:
                print(f"❌ Erreur sur plan {plan.id}: {e}")
                db.session.rollback()

def demarrer_scheduler():
    """Démarre le scheduler pour les tâches automatiques"""
    try:
        scheduler = BackgroundScheduler()
        
        # Vérifier les statuts toutes les heures
        scheduler.add_job(
            func=automatiser_statuts_audits,
            trigger="interval",
            hours=1,
            id="verif_statuts",
            name="Vérification automatique des statuts d'audit",
            replace_existing=True
        )
        
        # Vérifier les échéances tous les jours à 8h
        scheduler.add_job(
            func=verifier_echeances_et_alertes,
            trigger="cron",
            hour=8,
            minute=0,
            id="verif_echeances",
            name="Vérification des échéances et alertes",
            replace_existing=True
        )
        
        scheduler.start()
        print("✅ Scheduler démarré avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du démarrage du scheduler: {e}")


# ========================
# FONCTIONS DE SYNCHRONISATION
# ========================
def synchroniser_organigramme_complet(processus_id):
    try:
        processus = Processus.query.get(processus_id)
        if not processus: return False
        etapes_avec_position = EtapeProcessus.query.filter_by(processus_id=processus_id).filter(
            EtapeProcessus.position_x.isnot(None),
            EtapeProcessus.position_y.isnot(None)
        ).count()
        total_etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).count()
        processus.nb_etapes = total_etapes
        processus.nb_liens = LienProcessus.query.filter_by(processus_id=processus_id).count()
        processus.derniere_sync_organigramme = datetime.utcnow()
        processus.a_besoin_sync = False
        db.session.commit()
        print(f"✅ Synchronisation réussie: {etapes_avec_position}/{total_etapes} étapes positionnées")
        return True
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur synchronisation processus {processus_id}: {e}")
        return False

def synchroniser_etape_organigramme(etape_id, action_type, user_id):
    try:
        etape = EtapeProcessus.query.get(etape_id)
        if not etape: return False
        synchroniser_organigramme_complet(etape.processus_id)
        return True
    except Exception as e:
        print(f"❌ Erreur synchronisation étape {etape_id}: {e}")
        return False

from apscheduler.schedulers.background import BackgroundScheduler

def demarrer_scheduler():
    """Démarre le scheduler pour les tâches automatiques"""
    scheduler = BackgroundScheduler()
    
    # Vérifier les statuts toutes les heures
    scheduler.add_job(
        func=automatiser_statuts_audits,
        trigger="interval",
        hours=1,
        id="verif_statuts",
        name="Vérification automatique des statuts d'audit",
        replace_existing=True
    )
    
    # Vérifier les échéances tous les jours à 8h
    scheduler.add_job(
        func=verifier_echeances_et_alertes,
        trigger="cron",
        hour=8,
        minute=0,
        id="verif_echeances",
        name="Vérification des échéances et alertes",
        replace_existing=True
    )
    
    scheduler.start()
    print("✅ Scheduler démarré")

# Appeler dans le contexte de l'application
with app.app_context():
    demarrer_scheduler()

def declencher_mise_a_jour_risque(risque_id, action, utilisateur_id, donnees_supplementaires=None):
    """Déclencher une mise à jour automatique pour un risque"""
    risque = Risque.query.get(risque_id)
    if not risque:
        return
    
    # Récupérer les informations de la requête si disponibles
    from flask import request
    
    ip_address = None
    user_agent = None
    
    try:
        if request:
            ip_address = request.remote_addr
            user_agent = request.user_agent.string
    except RuntimeError:
        # Pas de contexte de requête (cela peut arriver dans certains cas)
        pass
    
    # Créer la description
    description = None
    if donnees_supplementaires:
        if isinstance(donnees_supplementaires, dict):
            description_parts = []
            for key, value in donnees_supplementaires.items():
                # Formater les valeurs spéciales
                if isinstance(value, list):
                    value = ', '.join(str(v) for v in value)
                elif isinstance(value, dict):
                    value = str(value)
                description_parts.append(f"{key}: {value}")
            description = "\n".join(description_parts)
        else:
            description = str(donnees_supplementaires)
    
    # Journaliser l'action
    journal = JournalActivite(
        utilisateur_id=utilisateur_id,
        action=action,
        description=description,
        entite_type='risque',
        entite_id=risque_id,
        ip_address=ip_address,
        user_agent=user_agent
    )
    db.session.add(journal)
    
    # Synchroniser les matrices si nécessaire
    actions_sync = [
        'champ_personnalise_ajoute', 'champ_personnalise_modifie',
        'fichier_ajoute', 'fichier_supprime', 'evaluation_modifiee',
        'kri_associe', 'kri_modifie', 'risque_modifie'
    ]
    
    if action in actions_sync:
        synchroniser_matrices_apres_modification(risque.cartographie_id)
    
    db.session.commit()

    
def journaliser_action(utilisateur_id, action, details=None, entite_type=None, entite_id=None):
    """Fonction utilitaire pour journaliser une action"""
    from flask import request
    
    ip_address = None
    user_agent = None
    
    try:
        if request:
            ip_address = request.remote_addr
            user_agent = request.user_agent.string
    except RuntimeError:
        pass
    
    journal = JournalActivite(
        utilisateur_id=utilisateur_id,
        action=action,
        details=details,  # ✅ CORRIGÉ : utilise 'details'
        entite_type=entite_type,
        entite_id=entite_id,
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    db.session.add(journal)
    db.session.commit()
    
    print(f"📝 Activité journalisée: {action} - {details}")
    
    return journal

def declencher_mise_a_jour_risque(risque_id, action, utilisateur_id, donnees_supplementaires=None):
    """Déclencher une mise à jour automatique pour un risque"""
    risque = Risque.query.get(risque_id)
    if not risque:
        return
    
    # Créer la description à partir des données supplémentaires
    description = None
    if donnees_supplementaires:
        # Convertir les données supplémentaires en texte descriptif
        if isinstance(donnees_supplementaires, dict):
            description_parts = []
            for key, value in donnees_supplementaires.items():
                description_parts.append(f"{key}: {value}")
            description = "\n".join(description_parts)
        else:
            description = str(donnees_supplementaires)
    
    # Journaliser l'action
    journal = JournalActivite(
        utilisateur_id=utilisateur_id,
        action=action,
        description=description,  # Utilisez 'description' au lieu de 'details'
        entite_type='risque',
        entite_id=risque_id
    )
    db.session.add(journal)
    
    # Synchroniser les matrices si nécessaire
    if action in ['champ_personnalise_ajoute', 'champ_personnalise_modifie', 'fichier_ajoute', 'fichier_supprime']:
        synchroniser_matrices_apres_modification(risque.cartographie_id)
    
    db.session.commit()

# ========================
# FONCTIONS DE PARAMÉTRAGE
# ========================


def get_config_fichiers():
    """Retourne la configuration des fichiers"""
    return {
        'extensions': list(app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'png', 'txt'})),
        'taille_max_mo': app.config.get('MAX_CONTENT_LENGTH', 10 * 1024 * 1024) // (1024 * 1024),
        'categories': ['document', 'image', 'analyse', 'autre']
    }

# Puis dans vos routes, utilisez :
config_fichiers = get_config_fichiers()

def synchroniser_configuration_champ(champ):
    """Synchroniser l'ajout d'un champ avec toutes les fiches de risque"""
    print(f"🔄 Synchronisation champ ajouté: {champ.nom_technique}")
    
    # Pour les champs obligatoires, créer des entrées vides pour tous les risques existants
    if champ.est_obligatoire and champ.est_actif:
        risques = Risque.query.filter_by(is_archived=False).all()
        
        for risque in risques:
            # Vérifier si le champ existe déjà
            existing = ChampPersonnaliseRisque.query.filter_by(
                risque_id=risque.id,
                nom_technique=champ.nom_technique
            ).first()
            
            if not existing:
                # Créer une entrée vide
                champ_perso = ChampPersonnaliseRisque(
                    risque_id=risque.id,
                    nom_technique=champ.nom_technique
                )
                # Définir une valeur par défaut si disponible
                if champ.valeurs_possibles and len(champ.valeurs_possibles) > 0:
                    champ_perso.set_valeur(champ.valeurs_possibles[0])
                else:
                    champ_perso.set_valeur('')
                db.session.add(champ_perso)
        
        db.session.commit()
        print(f"✅ Champ ajouté à {len(risques)} risques existants")

def synchroniser_modification_champ(champ):
    """Synchroniser la modification d'un champ"""
    print(f"🔄 Synchronisation modification champ: {champ.nom_technique}")
    
    # Mettre à jour les champs personnalisés existants si le nom d'affichage a changé
    # Cette logique peut être étendue selon les besoins
    pass

def declencher_mise_a_jour_risque(risque_id, action, utilisateur_id, donnees_supplementaires=None):
    """Déclencher une mise à jour automatique pour un risque"""
    risque = Risque.query.get(risque_id)
    if not risque:
        return
    
    # Récupérer les informations de la requête si disponibles
    from flask import request
    
    ip_address = None
    user_agent = None
    
    try:
        if request:
            ip_address = request.remote_addr
            user_agent = request.user_agent.string
    except RuntimeError:
        # Pas de contexte de requête
        pass
    
    # Créer les détails
    details = None
    if donnees_supplementaires:
        if isinstance(donnees_supplementaires, dict):
            details_parts = []
            for key, value in donnees_supplementaires.items():
                # Formater les valeurs spéciales
                if isinstance(value, list):
                    value = ', '.join(str(v) for v in value)
                elif isinstance(value, dict):
                    value = str(value)
                details_parts.append(f"{key}: {value}")
            details = "\n".join(details_parts)
        else:
            details = str(donnees_supplementaires)
    
    # Journaliser l'action avec 'details' (pas 'description')
    journal = JournalActivite(
        utilisateur_id=utilisateur_id,
        action=action,
        details=details,  # ✅ CORRIGÉ : utilise 'details'
        entite_type='risque',
        entite_id=risque_id,
        ip_address=ip_address,
        user_agent=user_agent
    )
    db.session.add(journal)
    
    # Synchroniser les matrices si nécessaire
    actions_sync = [
        'champ_personnalise_ajoute', 'champ_personnalise_modifie',
        'fichier_ajoute', 'fichier_supprime', 'evaluation_modifiee',
        'kri_associe', 'kri_modifie', 'risque_modifie'
    ]
    
    if action in actions_sync:
        synchroniser_matrices_apres_modification(risque.cartographie_id)
    
    db.session.commit()
    print(f"📝 Activité journalisée: {action} pour risque {risque_id}")

def synchroniser_matrices_apres_modification(cartographie_id):
    """Synchroniser les matrices après modification d'un risque"""
    try:
        # Import local pour éviter les dépendances circulaires
        from utils import synchroniser_matrices_apres_evaluation
        synchroniser_matrices_apres_evaluation(cartographie_id)
    except Exception as e:
        print(f"⚠️ Erreur synchronisation matrices: {e}")

# ------------------------------------------------------------
# DÉCORATEUR ADMIN
# ------------------------------------------------------------

def admin_required(f):
    """Décorateur qui vérifie que l'utilisateur est admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Veuillez vous connecter pour accéder à cette page.', 'error')
            return redirect(url_for('login'))
        
        if current_user.role != 'admin':
            flash('Accès non autorisé. Cette page est réservée aux administrateurs.', 'error')
            return redirect(url_for('dashboard'))
        
        return f(*args, **kwargs)
    return decorated_function

# ------------------------------------------------------------
# FONCTION DE JOURNALISATION
# ------------------------------------------------------------

def log_activity(utilisateur_id, action, details=None, entite_type=None, entite_id=None):
    """
    Journalise une activité utilisateur
    
    Args:
        utilisateur_id: ID de l'utilisateur
        action: Type d'action ('connexion', 'creation', 'modification', 'suppression', 'consultation')
        details: Description détaillée de l'action (paramètre renommé de 'description' à 'details')
        entite_type: Type d'entité concernée ('risque', 'audit', 'kri', 'utilisateur', etc.)
        entite_id: ID de l'entité concernée
    """
    try:
        # Récupérer l'adresse IP
        if request:
            if request.headers.get('X-Forwarded-For'):
                ip_address = request.headers.get('X-Forwarded-For').split(',')[0].strip()
            else:
                ip_address = request.remote_addr
        else:
            ip_address = socket.gethostbyname(socket.gethostname())
        
        # Récupérer l'user agent
        user_agent = request.user_agent.string if request else 'Système'
        
        # Créer l'entrée dans le journal
        journal = JournalActivite(
            utilisateur_id=utilisateur_id,
            action=action,
            details=details,  # CORRECTION : Utiliser 'details' au lieu de 'description'
            entite_type=entite_type,
            entite_id=entite_id,
            ip_address=ip_address,
            user_agent=user_agent
        )
        
        db.session.add(journal)
        db.session.commit()
        
        print(f"📝 Activité journalisée: {action} - {details}")
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur journalisation: {e}")


# ------------------------------------------------------------
# ROUTE POUR VOIR LE JOURNAL D'ACTIVITÉ
# ------------------------------------------------------------

@app.route('/admin/journal-activite')
@login_required
@admin_required
def admin_journal_activite():
    """Page d'administration du journal d'activité"""
    # Récupérer les activités récentes
    activites = JournalActivite.query.order_by(
        JournalActivite.date_creation.desc()
    ).limit(100).all()
    
    return render_template('admin/journal_activite.html',
                         activites=activites)

@app.route('/admin/utilisateurs')
@login_required
@csrf.exempt
@admin_required
def admin_utilisateurs():
    """Liste des utilisateurs"""
    users = User.query.order_by(User.username).all()
    return render_template('admin/utilisateurs.html', users=users)
# ========================
# ROUTES AUTHENTIFICATION
# ========================
@app.route('/login', methods=['GET', 'POST'])
@csrf.exempt
def login():
    """Page de connexion"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    form = LoginForm()
    
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        
        if user and user.check_password(form.password.data):
            if not user.is_active:
                flash('Ce compte est désactivé', 'error')
                return redirect(url_for('login'))
            
            login_user(user, remember=form.remember_me.data)
            next_page = request.args.get('next')
            
            # Journaliser la connexion (sans bloquer en cas d'erreur)
            try:
                log_activity(user.id, 'connexion', f"Utilisateur {user.username} connecté")
            except:
                print("⚠️ Échec journalisation connexion, poursuite normale")
            
            flash(f'Bienvenue {user.username}!', 'success')
            return redirect(next_page or url_for('dashboard'))
        else:
            # Journaliser les tentatives de connexion échouées
            try:
                if user:
                    log_activity(user.id, 'tentative_connexion', 
                               f"Tentative de connexion échouée pour {form.username.data}")
            except:
                pass
            
            flash('Nom d\'utilisateur ou mot de passe incorrect', 'error')
    
    # Rendu de la page de connexion
    return render_template('auth/login_fullscreen.html', form=form)

# app.py - AJOUTER CES ROUTES

# ------------------------------------------------------------
# ROUTES D'ADMINISTRATION
# ------------------------------------------------------------

def admin_required(f):
    """Décorateur pour restreindre l'accès aux administrateurs"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('login', next=request.url))
        if current_user.role != 'admin':
            flash('Accès refusé : droits administrateur requis', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function


@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    """Tableau de bord administration"""
    # Récupérer les statistiques
    stats = {
        'users_active': User.query.filter_by(is_active=True).count(),
        'users_total': User.query.count(),
        'risques_actifs': Risque.query.filter_by(is_archived=False).count(),
        'audits_en_cours': Audit.query.filter_by(statut='en_cours').count(),
        'kri_actifs': KRI.query.filter_by(est_actif=True).count(),
        'veilles_actives': VeilleReglementaire.query.filter_by(statut='en_vigueur').count()
    }
    
    # Récupérer les utilisateurs
    users = User.query.order_by(User.created_at.desc()).limit(50).all()
    
    # Récupérer les templates de permissions
    permission_templates = PermissionTemplate.query.order_by(PermissionTemplate.name).all()
    
    return render_template('admin/dashboard.html',
                         stats=stats,
                         users=users,
                         permission_templates=permission_templates)



@app.route('/admin/utilisateur/nouveau', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_nouvel_utilisateur():
    """Créer un nouvel utilisateur"""
    form = NouvelUtilisateurForm()
    
    # 1. TOUJOURS définir les choix AVANT la validation
    templates = PermissionTemplate.query.all()
    form.template_permissions.choices = [(0, 'Aucun template')] + [(t.id, t.name) for t in templates]
    
    if form.validate_on_submit():
        try:
            user = User(
                username=form.username.data,
                email=form.email.data,
                role=form.role.data,
                department=form.department.data,
                is_active=form.is_active.data
            )
            user.set_password(form.password.data)
            
            # Appliquer un template de permissions si sélectionné
            if form.template_permissions.data and int(form.template_permissions.data) != 0:
                template = PermissionTemplate.query.get(form.template_permissions.data)
                if template:
                    user.permissions = template.permissions
            
            db.session.add(user)
            db.session.commit()
            
            log_activity(current_user.id, 'creation', 
                        f"Création utilisateur {user.username} ({user.role})",
                        'utilisateur', user.id)
            
            flash(f'Utilisateur {user.username} créé avec succès', 'success')
            return redirect(url_for('admin_utilisateurs'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur: {str(e)}', 'error')
    
    # 2. Pas besoin de redéfinir les choix ici pour GET
    return render_template('admin/nouvel_utilisateur.html', form=form)

@app.route('/admin/utilisateur/<int:id>/editer', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_editer_utilisateur(id):
    """Éditer un utilisateur"""
    user = User.query.get_or_404(id)
    form = EditerUtilisateurForm(obj=user)
    
    # Définir les choices AVANT la validation
    templates = PermissionTemplate.query.all()
    form.template_permissions.choices = [(0, 'Aucun template')] + [(t.id, t.name) for t in templates]
    
    if form.validate_on_submit():
        try:
            form.populate_obj(user)
            
            if form.password.data:
                user.set_password(form.password.data)
            
            db.session.commit()
            
            log_activity(current_user.id, 'modification',
                        f"Modification utilisateur {user.username}",
                        'utilisateur', user.id)
            
            flash('Utilisateur mis à jour avec succès', 'success')
            return redirect(url_for('admin_utilisateurs'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur: {str(e)}', 'error')
    
    return render_template('admin/editer_utilisateur.html', form=form, user=user)

@app.route('/admin/utilisateur/<int:id>/permissions', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_gerer_permissions(id):
    """Gérer les permissions d'un utilisateur"""
    user = User.query.get_or_404(id)
    
    # Permissions disponibles
    all_permissions = {
        'dashboard': {
            'can_view_dashboard': 'Voir le tableau de bord',
            'can_view_reports': 'Consulter les rapports'
        },
        'risques': {
            'can_manage_risks': 'Gérer les risques',
            'can_export_data': 'Exporter les données'
        },
        'kri': {
            'can_manage_kri': 'Gérer les KRI'
        },
        'audit': {
            'can_manage_audit': 'Gérer les audits',
            'can_manage_plans_action': 'Gérer les plans d\'action'
        },
        'conformite': {
            'can_manage_regulatory': 'Gérer la veille réglementaire'
        },
        'processus': {
            'can_manage_logigram': 'Gérer les logigrammes'
        },
        'administration': {
            'can_manage_users': 'Gérer les utilisateurs',
            'can_manage_settings': 'Gérer les paramètres',
            'can_delete_data': 'Supprimer des données',
            'can_manage_permissions': 'Gérer les permissions'
        }
    }
    
    # Pour le formulaire, on n'a pas vraiment besoin d'un FlaskForm
    # On utilise juste le CSRF token
    from flask_wtf import FlaskForm
    class SimpleForm(FlaskForm):
        pass
    
    form = SimpleForm()
    
    if request.method == 'POST':
        try:
            # Récupérer les permissions depuis le formulaire
            new_permissions = {}
            for category in all_permissions.values():
                for perm_key in category.keys():
                    new_permissions[perm_key] = request.form.get(perm_key) == 'on'
            
            user.permissions = new_permissions
            db.session.commit()
            
            log_activity(current_user.id, 'modification',
                        f"Modification permissions utilisateur {user.username}",
                        'utilisateur', user.id)
            
            flash('Permissions mises à jour avec succès', 'success')
            return redirect(url_for('admin_utilisateurs'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur: {str(e)}', 'error')
    
    return render_template('admin/gerer_permissions.html', 
                         user=user, 
                         form=form,  # <-- IMPORTANT : passer form
                         all_permissions=all_permissions)

@app.route('/admin/utilisateur/<int:id>/supprimer')
@login_required
@admin_required
def admin_supprimer_utilisateur(id):
    """Supprimer un utilisateur"""
    if id == current_user.id:
        flash('Vous ne pouvez pas supprimer votre propre compte', 'error')
        return redirect(url_for('admin_utilisateurs'))
    
    user = User.query.get_or_404(id)
    
    try:
        log_activity(current_user.id, 'suppression',
                    f"Suppression utilisateur {user.username}",
                    'utilisateur', user.id)
        
        db.session.delete(user)
        db.session.commit()
        
        flash('Utilisateur supprimé avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur: {str(e)}', 'error')
    
    return redirect(url_for('admin_utilisateurs'))
# Filtre Jinja pour vérifier les permissions dans les templates
@app.template_filter('has_permission')
def has_permission_filter(user, permission):
    return user.has_permission(permission)

# Filtre pour formater les permissions
@app.template_filter('format_permissions')
def format_permissions_filter(permissions_dict):
    readable = {
        'can_view_dashboard': 'Voir tableau de bord',
        'can_manage_risks': 'Gérer les risques',
        'can_manage_kri': 'Gérer les KRI',
        'can_manage_audit': 'Gérer les audits',
        'can_manage_regulatory': 'Gérer la veille réglementaire',
        'can_manage_logigram': 'Gérer les logigrammes',
        'can_manage_users': 'Gérer les utilisateurs',
        'can_manage_settings': 'Gérer les paramètres',
        'can_export_data': 'Exporter des données',
        'can_view_reports': 'Consulter les rapports',
        'can_delete_data': 'Supprimer des données',
        'can_manage_permissions': 'Gérer les permissions'
    }
    
    result = []
    for perm, has_perm in permissions_dict.items():
        if has_perm and perm in readable:
            result.append(readable[perm])
    
    return result

@app.before_request
def check_permissions():
    """Vérifie les permissions pour chaque requête"""
    if current_user.is_authenticated:
        # Liste des endpoints protégés et leurs permissions requises
        protected_endpoints = {
            'liste_cartographies': 'can_manage_risks',
            'nouvelle_cartographie': 'can_manage_risks',
            'liste_kri': 'can_manage_kri',
            'nouveau_kri': 'can_manage_kri',
            'liste_audits': 'can_manage_audit',
            'nouvel_audit': 'can_manage_audit',
            'veille_reglementaire': 'can_manage_regulatory',
            'liste_logigrammes': 'can_manage_logigram',
            'admin_dashboard': 'can_manage_users',
            'admin_utilisateurs': 'can_manage_users',
            'rapports': 'can_view_reports',
            'export_risques': 'can_export_data'
        }
        
        endpoint = request.endpoint
        if endpoint in protected_endpoints:
            required_permission = protected_endpoints[endpoint]
            if not current_user.has_permission(required_permission):
                flash('Accès refusé : permissions insuffisantes', 'error')
                return redirect(url_for('dashboard'))

            

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ========================
# ROUTES PRINCIPALES
# ========================
@app.route('/')
@login_required
def dashboard():
    from sqlalchemy import func, and_
    from datetime import datetime, timedelta

    total_risques = Risque.query.filter_by(is_archived=False).count()
    
    # Nouveau code : Compter tous les KRI actifs, qu'ils soient liés à un risque ou non
    total_kri = KRI.query.filter_by(est_actif=True).count()
    
    # Calculer les statistiques par type
    kris_actifs = KRI.query.filter_by(est_actif=True, type_indicateur='kri').count()
    kpis_actifs = KRI.query.filter_by(est_actif=True, type_indicateur='kpi').count()
    
    # KRI avec alertes actives
    # Utiliser une sous-requête plus précise
    derniere_mesure_subq_kri = db.session.query(
        MesureKRI.kri_id,
        func.max(MesureKRI.date_mesure).label('max_date')
    ).group_by(MesureKRI.kri_id).subquery()
    
    # KRI avec seuil d'alerte dépassé
    kri_alertes = db.session.query(KRI).join(
        derniere_mesure_subq_kri, KRI.id==derniere_mesure_subq_kri.c.kri_id
    ).join(
        MesureKRI, and_(
            MesureKRI.kri_id==KRI.id,
            MesureKRI.date_mesure==derniere_mesure_subq_kri.c.max_date
        )
    ).filter(
        KRI.est_actif==True,
        KRI.seuil_alerte.isnot(None),
        MesureKRI.valeur.isnot(None)
    ).filter(
        db.or_(
            db.and_(
                KRI.sens_evaluation_seuil=='superieur',
                MesureKRI.valeur >= KRI.seuil_alerte
            ),
            db.and_(
                KRI.sens_evaluation_seuil=='inferieur',
                MesureKRI.valeur <= KRI.seuil_alerte
            )
        )
    ).count()
    
    # KRI à surveiller (proches du seuil)
    kri_a_surveiller = db.session.query(KRI).join(
        derniere_mesure_subq_kri, KRI.id==derniere_mesure_subq_kri.c.kri_id
    ).join(
        MesureKRI, and_(
            MesureKRI.kri_id==KRI.id,
            MesureKRI.date_mesure==derniere_mesure_subq_kri.c.max_date
        )
    ).filter(
        KRI.est_actif==True,
        KRI.seuil_alerte.isnot(None),
        MesureKRI.valeur.isnot(None)
    ).filter(
        db.or_(
            db.and_(
                KRI.sens_evaluation_seuil=='superieur',
                MesureKRI.valeur >= (KRI.seuil_alerte * 0.8),  # 80% du seuil
                MesureKRI.valeur < KRI.seuil_alerte
            ),
            db.and_(
                KRI.sens_evaluation_seuil=='inferieur',
                MesureKRI.valeur <= (KRI.seuil_alerte * 1.2),  # 120% du seuil
                MesureKRI.valeur > KRI.seuil_alerte
            )
        )
    ).count()
    
    # KRI sans mesures récentes (plus de 30 jours)
    date_limite = datetime.utcnow() - timedelta(days=30)
    kris_sans_mesures_recentes = db.session.query(KRI).outerjoin(
        derniere_mesure_subq_kri, KRI.id==derniere_mesure_subq_kri.c.kri_id
    ).filter(
        KRI.est_actif==True,
        KRI.frequence_mesure.isnot(None),
        db.or_(
            derniere_mesure_subq_kri.c.max_date.is_(None),
            derniere_mesure_subq_kri.c.max_date < date_limite.date()
        )
    ).count()
    
    # Logigrammes
    total_logigrammes = ProcessusActivite.query.filter_by(created_by=current_user.id).count()
    logigrammes_actifs = ProcessusActivite.query.filter_by(
        created_by=current_user.id, 
        is_archived=False
    ).count()
    
    # Processus pour compatibilité
    total_processus = Processus.query.count()
    processus_actifs = Processus.query.filter_by(statut='actif').count()
    
    # Veilles actives
    veilles_actives = VeilleReglementaire.query.filter_by(
        statut='en_vigueur', 
        is_active=True, 
        is_archived=False
    ).count()
    
    # Actions retardées
    actions_retardees = ActionConformite.query.filter(
        ActionConformite.date_echeance < datetime.now().date(),
        ActionConformite.statut.in_(['a_faire', 'en_cours']),
        ActionConformite.is_archived == False
    ).join(VeilleReglementaire).filter(
        VeilleReglementaire.is_active == True,
        VeilleReglementaire.is_archived == False
    ).count()

    # Calcul niveaux risques
    derniere_eval_subq = db.session.query(
        EvaluationRisque.risque_id,
        func.max(EvaluationRisque.created_at).label('max_date')
    ).group_by(EvaluationRisque.risque_id).subquery()

    niveaux_risques = db.session.query(
        EvaluationRisque.niveau_risque, func.count(EvaluationRisque.id)
    ).select_from(EvaluationRisque).join(
        derniere_eval_subq,
        and_(
            EvaluationRisque.risque_id==derniere_eval_subq.c.risque_id,
            EvaluationRisque.created_at==derniere_eval_subq.c.max_date
        )
    ).join(Risque, EvaluationRisque.risque_id==Risque.id
    ).filter(Risque.is_archived==False, EvaluationRisque.niveau_risque.isnot(None)
    ).group_by(EvaluationRisque.niveau_risque).all()

    risques_faibles = risques_moyens = risques_eleves = risques_critiques_count = 0
    for niveau, count in niveaux_risques:
        if niveau=='Faible': risques_faibles=count
        elif niveau=='Moyen': risques_moyens=count
        elif niveau=='Élevé': risques_eleves=count
        elif niveau=='Critique': risques_critiques_count=count

    # Risques critiques
    risques_critiques_list = db.session.query(Risque, EvaluationRisque
    ).select_from(EvaluationRisque).join(
        derniere_eval_subq,
        and_(
            EvaluationRisque.risque_id==derniere_eval_subq.c.risque_id,
            EvaluationRisque.created_at==derniere_eval_subq.c.max_date
        )
    ).join(Risque, EvaluationRisque.risque_id==Risque.id
    ).filter(Risque.is_archived==False, EvaluationRisque.niveau_risque=='Critique'
    ).order_by(EvaluationRisque.score_risque.desc()
    ).limit(10).all()

    risques_critiques_formatted = [{'risque': r, 'evaluation': e} for r, e in risques_critiques_list]

    # Cartographies récentes
    cartographies = Cartographie.query.outerjoin(Risque, and_(
        Risque.cartographie_id==Cartographie.id, Risque.is_archived==False
    )).group_by(Cartographie.id).having(func.count(Risque.id)>0
    ).order_by(Cartographie.created_at.desc()
    ).limit(5).all()

    # Derniers KRI créés/modifiés
    derniers_kris = KRI.query.filter_by(est_actif=True).order_by(
        KRI.updated_at.desc()
    ).limit(5).all()

    # Tendance globale
    score_risque_moyen = db.session.query(func.avg(EvaluationRisque.score_risque)
    ).select_from(EvaluationRisque).join(
        derniere_eval_subq,
        and_(
            EvaluationRisque.risque_id==derniere_eval_subq.c.risque_id,
            EvaluationRisque.created_at==derniere_eval_subq.c.max_date
        )
    ).join(Risque
    ).filter(Risque.is_archived==False
    ).scalar()

    score_risque_moyen = round(score_risque_moyen,2) if score_risque_moyen else 0
    if score_risque_moyen<8:
        tendance_globale, couleur_tendance = 'positive','success'
    elif score_risque_moyen<16:
        tendance_globale, couleur_tendance = 'neutre','warning'
    else:
        tendance_globale, couleur_tendance = 'negative','danger'

    # Pourcentage de risques critiques
    pourcentage_critiques = 0
    if total_risques > 0:
        pourcentage_critiques = round((risques_critiques_count / total_risques) * 100, 1)

    return render_template('dashboard.html',
        total_risques=total_risques,
        total_kri=total_kri,  # Maintenant correctement calculé
        total_logigrammes=total_logigrammes,
        total_processus=total_processus,
        veilles_actives=veilles_actives,
        risques_critiques=risques_critiques_formatted,
        risques_faibles=risques_faibles,
        risques_moyens=risques_moyens,
        risques_eleves=risques_eleves,
        risques_critiques_count=risques_critiques_count,
        pourcentage_critiques=pourcentage_critiques,
        actions_retardees=actions_retardees,
        kri_alertes=kri_alertes,
        logigrammes_actifs=logigrammes_actifs,
        processus_actifs=processus_actifs,
        cartographies=cartographies,
        score_risque_moyen=score_risque_moyen,
        tendance_globale=tendance_globale,
        couleur_tendance=couleur_tendance,
        datetime=datetime,
        # Nouvelles données KRI
        kris_avec_alertes=kri_alertes,
        kris_sans_mesures_recentes=kris_sans_mesures_recentes,
        kri_a_surveiller=kri_a_surveiller,
        derniers_kris=derniers_kris,
        kris_count=kris_actifs,      # KRI actifs
        kpis_count=kpis_actifs       # KPI actifs
    )
@app.route('/export/dashboard')
@login_required
def export_dashboard():
    """Export des données du dashboard en PDF"""
    try:
        from weasyprint import HTML
        import tempfile
        import os
        
        # Récupérer les données du dashboard - EXCLURE LES RISQUES ET KRI ARCHIVÉS
        total_risques = Risque.query.filter_by(is_archived=False).count()
        total_kri = KRI.query.join(Risque).filter(
            Risque.is_archived == False,
            KRI.est_actif == True
        ).count()
        total_processus = Processus.query.count()
        veilles_actives = VeilleReglementaire.query.filter_by(statut='en_vigueur').count()
        
        # Calcul des risques par niveau - EXCLURE LES RISQUES ARCHIVÉS
        risques_faibles = 0
        risques_moyens = 0
        risques_eleves = 0
        risques_critiques_count = 0
        
        for risque in Risque.query.filter_by(is_archived=False).all():
            derniere_eval = EvaluationRisque.query.filter_by(
                risque_id=risque.id
            ).order_by(EvaluationRisque.created_at.desc()).first()
            
            if derniere_eval:
                if derniere_eval.niveau_risque == 'Faible':
                    risques_faibles += 1
                elif derniere_eval.niveau_risque == 'Moyen':
                    risques_moyens += 1
                elif derniere_eval.niveau_risque == 'Élevé':
                    risques_eleves += 1
                elif derniere_eval.niveau_risque == 'Critique':
                    risques_critiques_count += 1
        
        # Générer le HTML pour l'export
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Tableau de Bord - Export</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ text-align: center; border-bottom: 2px solid #333; padding-bottom: 10px; margin-bottom: 20px; }}
                .stats {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; margin-bottom: 30px; }}
                .stat-card {{ border: 1px solid #ddd; padding: 15px; border-radius: 5px; background: #f8f9fa; }}
                .chart-section {{ margin: 20px 0; }}
                .risk-levels {{ display: flex; justify-content: space-between; margin-top: 20px; }}
                .risk-level {{ text-align: center; padding: 15px; border-radius: 8px; flex: 1; margin: 0 5px; }}
                .critical {{ background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }}
                .high {{ background-color: #ffe5d0; color: #856404; border: 1px solid #ffeaa7; }}
                .medium {{ background-color: #fff3cd; color: #856404; border: 1px solid #ffeaa7; }}
                .low {{ background-color: #d1ecf1; color: #0c5460; border: 1px solid #bee5eb; }}
                .stat-card h3 {{ margin-top: 0; color: #495057; }}
                .stat-card p {{ margin-bottom: 0; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1 style="color: #2c3e50; margin-bottom: 10px;">Tableau de Bord - Contrôle Interne</h1>
                <p style="color: #6c757d;">Export généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}</p>
            </div>
            
            <div class="stats">
                <div class="stat-card">
                    <h3>Total Risques Actifs</h3>
                    <p style="font-size: 24px; font-weight: bold; color: #007bff;">{total_risques}</p>
                </div>
                <div class="stat-card">
                    <h3>KRI Actifs</h3>
                    <p style="font-size: 24px; font-weight: bold; color: #28a745;">{total_kri}</p>
                </div>
                <div class="stat-card">
                    <h3>Processus</h3>
                    <p style="font-size: 24px; font-weight: bold; color: #17a2b8;">{total_processus}</p>
                </div>
                <div class="stat-card">
                    <h3>Veilles Actives</h3>
                    <p style="font-size: 24px; font-weight: bold; color: #ffc107;">{veilles_actives}</p>
                </div>
            </div>
            
            <div class="chart-section">
                <h2 style="color: #2c3e50; border-bottom: 1px solid #dee2e6; padding-bottom: 10px;">Répartition des Risques Actifs</h2>
                <div class="risk-levels">
                    <div class="risk-level low">
                        <h3>Faible</h3>
                        <p style="font-size: 24px; font-weight: bold; margin: 10px 0;">{risques_faibles}</p>
                    </div>
                    <div class="risk-level medium">
                        <h3>Moyen</h3>
                        <p style="font-size: 24px; font-weight: bold; margin: 10px 0;">{risques_moyens}</p>
                    </div>
                    <div class="risk-level high">
                        <h3>Élevé</h3>
                        <p style="font-size: 24px; font-weight: bold; margin: 10px 0;">{risques_eleves}</p>
                    </div>
                    <div class="risk-level critical">
                        <h3>Critique</h3>
                        <p style="font-size: 24px; font-weight: bold; margin: 10px 0;">{risques_critiques_count}</p>
                    </div>
                </div>
            </div>

            <div style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #dee2e6;">
                <p style="color: #6c757d; font-size: 12px; text-align: center;">
                    Système de Management Intégré - Généré automatiquement<br>
                    <strong>Note :</strong> Les risques et KRI archivés sont exclus de ces statistiques
                </p>
            </div>
        </body>
        </html>
        """
        
        # Créer un fichier temporaire pour le PDF
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
            HTML(string=html_content).write_pdf(f.name)
            
            # Lire le fichier PDF
            with open(f.name, 'rb') as pdf_file:
                pdf_data = pdf_file.read()
            
            # Supprimer le fichier temporaire
            os.unlink(f.name)
        
        # Retourner le PDF
        from flask import Response
        response = Response(pdf_data, mimetype='application/pdf')
        response.headers['Content-Disposition'] = f'attachment; filename=dashboard_export_{datetime.now().strftime("%Y%m%d_%H%M")}.pdf'
        return response
        
    except ImportError:
        # Fallback vers l'export CSV si WeasyPrint n'est pas installé
        return export_dashboard_csv()
    except Exception as e:
        flash(f'Erreur lors de l\'export: {str(e)}', 'error')
        return redirect(url_for('dashboard'))

def export_dashboard_csv():
    """Export de secours en CSV si WeasyPrint n'est pas disponible"""
    try:
        import csv
        from io import StringIO
        from flask import Response
        from datetime import datetime
        
        # Récupérer les mêmes données
        total_risques = Risque.query.count()
        total_kri = KRI.query.count()
        total_processus = Processus.query.count()
        veilles_actives = VeilleReglementaire.query.filter_by(statut='en_vigueur').count()
        
        # Calcul des risques par niveau
        risques_faibles = 0
        risques_moyens = 0
        risques_eleves = 0
        risques_critiques_count = 0
        
        for risque in Risque.query.all():
            derniere_eval = EvaluationRisque.query.filter_by(
                risque_id=risque.id
            ).order_by(EvaluationRisque.created_at.desc()).first()
            
            if derniere_eval:
                if derniere_eval.niveau_risque == 'Faible':
                    risques_faibles += 1
                elif derniere_eval.niveau_risque == 'Moyen':
                    risques_moyens += 1
                elif derniere_eval.niveau_risque == 'Élevé':
                    risques_eleves += 1
                elif derniere_eval.niveau_risque == 'Critique':
                    risques_critiques_count += 1
        
        # Créer un fichier CSV en mémoire
        output = StringIO()
        writer = csv.writer(output)
        
        # En-têtes
        writer.writerow(['TABLEAU DE BORD - CONTRÔLE INTERNE'])
        writer.writerow(['Export généré le', datetime.now().strftime('%d/%m/%Y à %H:%M')])
        writer.writerow([])
        
        # Statistiques principales
        writer.writerow(['STATISTIQUES PRINCIPALES'])
        writer.writerow(['Total Risques', total_risques])
        writer.writerow(['KRI Actifs', total_kri])
        writer.writerow(['Processus', total_processus])
        writer.writerow(['Veilles Actives', veilles_actives])
        writer.writerow([])
        
        # Répartition des risques
        writer.writerow(['RÉPARTITION DES RISQUES'])
        writer.writerow(['Niveau', 'Nombre'])
        writer.writerow(['Faible', risques_faibles])
        writer.writerow(['Moyen', risques_moyens])
        writer.writerow(['Élevé', risques_eleves])
        writer.writerow(['Critique', risques_critiques_count])
        writer.writerow([])
        writer.writerow(['Total', risques_faibles + risques_moyens + risques_eleves + risques_critiques_count])
        
        # Préparer la réponse
        output.seek(0)
        response = Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={
                'Content-Disposition': f'attachment; filename=dashboard_export_{datetime.now().strftime("%Y%m%d_%H%M")}.csv'
            }
        )
        
        return response
        
    except Exception as e:
        flash(f'Erreur lors de l\'export CSV: {str(e)}', 'error')
        return redirect(url_for('dashboard'))

# app.py - AJOUTER CES FONCTIONS ET ROUTES

# ------------------------------------------------------------
# FONCTIONS UTILITAIRES POUR LE PARAMETRAGE
# ------------------------------------------------------------

def get_parametres_evaluation():
    """Récupère tous les paramètres d'évaluation depuis la base"""
    parametres = {}
    
    try:
        # Récupérer les paramètres par catégorie
        categories = ['impact', 'probabilite', 'maitrise']
        
        for categorie in categories:
            params = ParametreEvaluation.query.filter_by(
                categorie=categorie, 
                est_actif=True
            ).order_by('niveau').all()
            
            parametres[categorie] = {
                str(param.niveau): {
                    'nom_court': param.nom_court,
                    'description': param.description_longue or '',
                    'couleur': param.couleur_hex or get_couleur_par_defaut(categorie, param.niveau)
                }
                for param in params
            }
            
        # Récupérer les sections du guide
        guide_sections = GuideEvaluation.query.filter_by(
            est_actif=True
        ).order_by('ordre').all()
        
        parametres['guide'] = {
            section.section: {
                'titre': section.titre,
                'contenu': section.contenu or ''
            }
            for section in guide_sections
        }
        
    except Exception as e:
        print(f"⚠️ Erreur chargement paramètres: {e}")
        parametres = get_parametres_par_defaut()
    
    return parametres


def get_parametres_par_defaut():
    """Retourne les paramètres par défaut si la base n'est pas configurée"""
    return {
        'impact': {
            '1': {'nom_court': 'Négligeable', 'description': 'Impact minime sur les objectifs - Pertes < 1% du CA', 'couleur': '#28a745'},
            '2': {'nom_court': 'Mineur', 'description': 'Impact limité - Pertes 1-5% CA - Dérèglement opérationnel mineur', 'couleur': '#7ebf45'},
            '3': {'nom_court': 'Modéré', 'description': 'Impact significatif - Pertes 5-10% CA - Atteinte à la réputation', 'couleur': '#ffc107'},
            '4': {'nom_court': 'Important', 'description': 'Impact majeur - Pertes 10-20% CA - Non-conformité réglementaire', 'couleur': '#fd7e14'},
            '5': {'nom_court': 'Critique', 'description': 'Impact catastrophique - Pertes > 20% CA - Arrêt d\'activité - Sanctions majeures', 'couleur': '#dc3545'}
        },
        'probabilite': {
            '1': {'nom_court': 'Très rare', 'description': 'Moins d\'une fois tous les 5 ans - Probabilité < 5%', 'couleur': '#28a745'},
            '2': {'nom_court': 'Rare', 'description': 'Une fois tous les 1-2 ans - Probabilité 5-20%', 'couleur': '#7ebf45'},
            '3': {'nom_court': 'Possible', 'description': 'Plusieurs fois par an - Probabilité 20-50%', 'couleur': '#ffc107'},
            '4': {'nom_court': 'Probable', 'description': 'Une fois par mois - Probabilité 50-80%', 'couleur': '#fd7e14'},
            '5': {'nom_court': 'Très probable', 'description': 'Une fois par semaine ou plus - Probabilité > 80%', 'couleur': '#dc3545'}
        },
        'maitrise': {
            '1': {'nom_court': 'Insuffisant', 'description': 'Contrôles inexistants ou inefficaces - Aucune documentation', 'couleur': '#dc3545'},
            '2': {'nom_court': 'Partiel', 'description': 'Contrôles basiques - Couverture limitée - Documentation incomplète', 'couleur': '#fd7e14'},
            '3': {'nom_court': 'Adéquat', 'description': 'Contrôles standard - Couverture acceptable - Documentation de base', 'couleur': '#ffc107'},
            '4': {'nom_court': 'Bon', 'description': 'Contrôles robustes - Couverture étendue - Documentation complète', 'couleur': '#7ebf45'},
            '5': {'nom_court': 'Excellent', 'description': 'Contrôles optimisés - Couverture complète - Documentation exemplaire', 'couleur': '#28a745'}
        }
    }


def get_couleur_par_defaut(categorie, niveau):
    """Retourne la couleur par défaut selon la catégorie et le niveau"""
    couleurs = {
        'impact': ['#28a745', '#7ebf45', '#ffc107', '#fd7e14', '#dc3545'],
        'probabilite': ['#28a745', '#7ebf45', '#ffc107', '#fd7e14', '#dc3545'],
        'maitrise': ['#dc3545', '#fd7e14', '#ffc107', '#7ebf45', '#28a745']  # Inversé
    }
    
    if categorie in couleurs and 1 <= niveau <= 5:
        return couleurs[categorie][niveau - 1]
    
    return '#28a745'


def init_parametres_par_defaut():
    """Initialise les paramètres par défaut dans la base"""
    try:
        # Vérifier si des paramètres existent déjà
        if ParametreEvaluation.query.count() == 0:
            print("🔄 Initialisation des paramètres d'évaluation par défaut...")
            
            parametres_defaut = get_parametres_par_defaut()
            
            for categorie, niveaux in parametres_defaut.items():
                for niveau_str, valeurs in niveaux.items():
                    niveau = int(niveau_str)
                    
                    param = ParametreEvaluation(
                        categorie=categorie,
                        niveau=niveau,
                        nom_court=valeurs['nom_court'],
                        description_longue=valeurs['description'],
                        couleur_hex=valeurs['couleur'],
                        ordre=niveau,
                        est_actif=True
                    )
                    db.session.add(param)
            
            # Initialiser le guide
            sections_guide = [
                {
                    'section': 'phase1',
                    'titre': 'Phase 1 - Pré-évaluation',
                    'contenu': '<p><strong>Objectif:</strong> Identification initiale du risque</p><p><strong>Acteur:</strong> Référent métier</p><p><strong>Livrable:</strong> Score préliminaire</p>',
                    'ordre': 1
                },
                {
                    'section': 'phase2',
                    'titre': 'Phase 2 - Validation',
                    'contenu': '<p><strong>Objectif:</strong> Validation et ajustement</p><p><strong>Acteur:</strong> Comité de validation</p><p><strong>Livrable:</strong> Score validé</p>',
                    'ordre': 2
                },
                {
                    'section': 'phase3',
                    'titre': 'Phase 3 - Confirmation',
                    'contenu': '<p><strong>Objectif:</strong> Finalisation et reporting</p><p><strong>Acteur:</strong> Évaluateur final</p><p><strong>Livrable:</strong> Score définitif</p>',
                    'ordre': 3
                },
                {
                    'section': 'matrice',
                    'titre': 'Matrice des Risques',
                    'contenu': '<table class="table table-sm"><thead><tr><th>Score</th><th>Niveau</th><th>Interprétation</th></tr></thead><tbody><tr><td>1-4</td><td>Faible</td><td>Risque acceptable</td></tr><tr><td>5-10</td><td>Moyen</td><td>Surveillance nécessaire</td></tr><tr><td>11-16</td><td>Élevé</td><td>Action corrective requise</td></tr><tr><td>17-25</td><td>Critique</td><td>Traitement urgent</td></tr></tbody></table>',
                    'ordre': 4
                }
            ]
            
            for section in sections_guide:
                guide = GuideEvaluation(
                    section=section['section'],
                    titre=section['titre'],
                    contenu=section['contenu'],
                    ordre=section['ordre'],
                    est_actif=True
                )
                db.session.add(guide)
            
            db.session.commit()
            print("✅ Paramètres d'évaluation initialisés avec succès")
        
        return True
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur initialisation paramètres: {e}")
        return False

@app.context_processor
def utility_processor():
    def get_file_size(filepath):
        # La même fonction que ci-dessus
        try:
            if os.path.exists(filepath):
                size = os.path.getsize(filepath)
                if size < 1024:
                    return f"{size} B"
                elif size < 1024 * 1024:
                    return f"{size/1024:.1f} KB"
                else:
                    return f"{size/(1024*1024):.1f} MB"
            return "N/A"
        except:
            return "N/A"
    
    return dict(get_file_size=get_file_size)

# ------------------------------------------------------------
# ROUTES D'ADMINISTRATION
# ------------------------------------------------------------

@app.route('/admin/parametres-evaluation')
@login_required
@admin_required
def admin_parametres_evaluation():
    """Page d'administration des paramètres d'évaluation"""
    
    # Initialiser les paramètres si nécessaire
    init_parametres_par_defaut()
    
    # Récupérer les paramètres
    parametres_impact = ParametreEvaluation.query.filter_by(categorie='impact').order_by('niveau').all()
    parametres_probabilite = ParametreEvaluation.query.filter_by(categorie='probabilite').order_by('niveau').all()
    parametres_maitrise = ParametreEvaluation.query.filter_by(categorie='maitrise').order_by('ordre').all()
    
    # Récupérer le guide
    guide_sections = GuideEvaluation.query.order_by('ordre').all()
    
    # Pour l'instant, on utilise des couleurs par défaut
    couleurs_matrise = {
        'faible': '#28a745',
        'moyen': '#ffc107',
        'eleve': '#fd7e14',
        'critique': '#dc3545'
    }
    
    couleurs_phases = {
        'phase1': '#007bff',
        'phase2': '#ffc107',
        'phase3': '#28a745'
    }
    
    return render_template('admin/parametres_evaluation.html',
                         parametres_impact=parametres_impact,
                         parametres_probabilite=parametres_probabilite,
                         parametres_maitrise=parametres_maitrise,
                         guide_sections=guide_sections,
                         couleurs_matrise=couleurs_matrise,
                         couleurs_phases=couleurs_phases)


@app.route('/admin/save-parametres', methods=['POST'])
@csrf.exempt
@login_required
@admin_required
def admin_save_parametres():
    """Sauvegarde les paramètres d'évaluation"""
    
    categorie = request.form.get('categorie')
    
    try:
        # Récupérer tous les paramètres de cette catégorie
        parametres = ParametreEvaluation.query.filter_by(categorie=categorie).all()
        
        for param in parametres:
            param_id = str(param.id)
            
            # Mettre à jour les champs
            param.nom_court = request.form.get(f'nom_court_{param_id}', param.nom_court)
            param.description_longue = request.form.get(f'description_{param_id}', '')
            param.couleur_hex = request.form.get(f'couleur_{param_id}', param.couleur_hex)
            param.est_actif = bool(request.form.get(f'actif_{param_id}'))
            
            if categorie == 'maitrise':
                param.ordre = int(request.form.get(f'ordre_{param_id}', param.ordre))
            
            param.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # Invalider le cache des paramètres
        app.config['PARAMETRES_CACHE'] = None
        
        flash(f'✅ Paramètres {categorie} mis à jour avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'❌ Erreur lors de la sauvegarde: {str(e)}', 'error')
    
    return redirect(url_for('admin_parametres_evaluation', _anchor=f'{categorie}-tab'))


@app.route('/admin/save-guide', methods=['POST'])
@csrf.exempt
@login_required
@admin_required
def admin_save_guide():
    """Sauvegarde le guide d'évaluation"""
    
    try:
        # Récupérer toutes les sections du guide
        sections = GuideEvaluation.query.all()
        
        for section in sections:
            section_id = str(section.id)
            
            # Mettre à jour les champs
            section.titre = request.form.get(f'titre_{section_id}', section.titre)
            section.contenu = request.form.get(f'contenu_{section_id}', '')
            section.est_actif = bool(request.form.get(f'actif_{section_id}'))
            section.ordre = int(request.form.get(f'ordre_{section_id}', section.ordre))
            section.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # Invalider le cache
        app.config['PARAMETRES_CACHE'] = None
        
        flash('✅ Guide d\'évaluation mis à jour avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'❌ Erreur lors de la sauvegarde: {str(e)}', 'error')
    
    return redirect(url_for('admin_parametres_evaluation', _anchor='guide-tab'))



@app.route('/admin/save-couleurs', methods=['POST'])
@csrf.exempt
@login_required
@admin_required
def admin_save_couleurs():
    """Sauvegarde les couleurs personnalisées"""
    
    try:
        # Pour l'instant, on pourrait stocker dans une table dédiée ou en configuration
        # Ici, on montre le concept, à adapter selon vos besoins
        
        couleurs = {
            'matrice_faible': request.form.get('couleur_faible'),
            'matrice_moyen': request.form.get('couleur_moyen'),
            'matrice_eleve': request.form.get('couleur_eleve'),
            'matrice_critique': request.form.get('couleur_critique'),
            'phase1': request.form.get('couleur_phase1'),
            'phase2': request.form.get('couleur_phase2'),
            'phase3': request.form.get('couleur_phase3'),
        }
        
        # Vous pourriez stocker dans une table Configuration
        # Pour l'exemple, on utilise un cache en session
        session['couleurs_personnalisees'] = couleurs
        
        flash('✅ Couleurs personnalisées sauvegardées avec succès', 'success')
        
    except Exception as e:
        flash(f'❌ Erreur lors de la sauvegarde: {str(e)}', 'error')
    
    return redirect(url_for('admin_parametres_evaluation', _anchor='couleurs-tab'))


# ------------------------------------------------------------
# FONCTIONS POUR LE TEMPLATE D'ÉVALUATION
# ------------------------------------------------------------
# Routes pour la gestion des templates de permissions
# ========================
# ROUTES POUR TEMPLATES DE PERMISSIONS
# ========================

# Ajouter après les imports
@app.template_filter('split')
def split_filter(s, delimiter=' '):
    """Filtre pour splitter une chaîne de caractères"""
    return s.split(delimiter)

@app.template_filter('last')
def last_filter(lst):
    """Retourne le dernier élément d'une liste"""
    if lst and hasattr(lst, '__len__'):
        return lst[-1] if len(lst) > 0 else ''
    return ''# Ajouter après les imports
@app.template_filter('split')
def split_filter(s, delimiter=' '):
    """Filtre pour splitter une chaîne de caractères"""
    return s.split(delimiter)

@app.template_filter('last')
def last_filter(lst):
    """Retourne le dernier élément d'une liste"""
    if lst and hasattr(lst, '__len__'):
        return lst[-1] if len(lst) > 0 else ''
    return ''

@app.route('/admin/templates-permissions')
@login_required
@admin_required
def admin_templates_permissions():
    """Page de gestion des templates de permissions"""
    templates = PermissionTemplate.query.order_by(PermissionTemplate.name).all()
    return render_template('admin/templates_permissions.html', templates=templates)

@app.route('/admin/template/nouveau', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_nouveau_template():
    """Créer un nouveau template de permissions"""
    form = PermissionTemplateForm()
    
    # Définir les choices pour le champ role AVANT la validation
    # Rôles disponibles dans l'application
    form.role.choices = [
        ('admin', 'Administrateur'),
        ('manager', 'Manager'),
        ('user', 'Utilisateur standard'),
        ('auditor', 'Auditeur'),
        ('compliance', 'Responsable Conformité'),
        ('risk_manager', 'Risk Manager'),
        ('referent', 'Référent métier'),
        ('viewer', 'Consultant (lecture seule)')
    ]
    
    if form.validate_on_submit():
        try:
            template = PermissionTemplate(
                name=form.name.data,
                description=form.description.data,
                role=form.role.data,
                permissions={
                    'dashboard': {
                        'can_view_dashboard': form.can_view_dashboard.data,
                        'can_view_reports': form.can_view_reports.data
                    },
                    'risques': {
                        'can_manage_risks': form.can_manage_risks.data,
                        'can_export_data': form.can_export_data.data
                    },
                    'kri': {
                        'can_manage_kri': form.can_manage_kri.data
                    },
                    'audit': {
                        'can_manage_audit': form.can_manage_audit.data,
                        'can_manage_plans_action': form.can_manage_plans_action.data
                    },
                    'conformite': {
                        'can_manage_regulatory': form.can_manage_regulatory.data
                    },
                    'processus': {
                        'can_manage_logigram': form.can_manage_logigram.data
                    },
                    'administration': {
                        'can_manage_users': form.can_manage_users.data,
                        'can_manage_settings': form.can_manage_settings.data,
                        'can_delete_data': form.can_delete_data.data,
                        'can_manage_permissions': form.can_manage_permissions.data
                    },
                    'advanced': {
                        'can_access_all_departments': form.can_access_all_departments.data,
                        'can_archive_data': form.can_archive_data.data,
                        'can_validate_risks': form.can_validate_risks.data,
                        'can_confirm_evaluations': form.can_confirm_evaluations.data
                    }
                }
            )
            
            db.session.add(template)
            db.session.commit()
            
            # Journaliser l'action
            log_activity(current_user.id, 'creation', 
                        f"Création template permissions {template.name}",
                        'template_permissions', template.id)
            
            flash(f'Template {template.name} créé avec succès', 'success')
            return redirect(url_for('admin_templates_permissions'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    # Si c'est une requête GET ou si la validation a échoué,
    # les choix sont déjà définis au début de la fonction
    return render_template('admin/nouveau_template.html', form=form)


@app.route('/admin/template/<int:id>/editer', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_editer_template(id):
    """Éditer un template de permissions"""
    template = PermissionTemplate.query.get_or_404(id)
    form = PermissionTemplateForm(obj=template)
    
    if form.validate_on_submit():
        try:
            template.name = form.name.data
            template.description = form.description.data
            template.role = form.role.data
            template.permissions = {
                'can_view_dashboard': form.can_view_dashboard.data,
                'can_manage_risks': form.can_manage_risks.data,
                'can_manage_kri': form.can_manage_kri.data,
                'can_manage_audit': form.can_manage_audit.data,
                'can_manage_regulatory': form.can_manage_regulatory.data,
                'can_manage_logigram': form.can_manage_logigram.data,
                'can_manage_users': form.can_manage_users.data,
                'can_manage_settings': form.can_manage_settings.data,
                'can_export_data': form.can_export_data.data,
                'can_view_reports': form.can_view_reports.data,
                'can_delete_data': form.can_delete_data.data,
                'can_manage_permissions': form.can_manage_permissions.data,
                'can_access_all_departments': form.can_access_all_departments.data,
                'can_archive_data': form.can_archive_data.data,
                'can_validate_risks': form.can_validate_risks.data,
                'can_confirm_evaluations': form.can_confirm_evaluations.data
            }
            template.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            log_activity(current_user.id, 'modification',
                        f"Modification template permissions {template.name}",
                        'template_permissions', template.id)
            
            flash('Template mis à jour avec succès', 'success')
            return redirect(url_for('admin_templates_permissions'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la modification: {str(e)}', 'error')
    
    # Pré-remplir le formulaire
    if template.permissions:
        for key, value in template.permissions.items():
            if hasattr(form, key):
                getattr(form, key).data = value
    
    return render_template('admin/editer_template.html', form=form, template=template)


@app.route('/admin/template/<int:id>/supprimer')
@login_required
@admin_required
def admin_supprimer_template(id):
    """Supprimer un template de permissions"""
    template = PermissionTemplate.query.get_or_404(id)
    
    try:
        log_activity(current_user.id, 'suppression',
                    f"Suppression template permissions {template.name}",
                    'template_permissions', template.id)
        
        db.session.delete(template)
        db.session.commit()
        
        flash('Template supprimé avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('admin_templates_permissions'))


# ========================
# ROUTES POUR NOTIFICATIONS (À IMPLÉMENTER)
# ========================

@app.route('/admin/notifications')
@login_required
@admin_required
def admin_notifications():
    """Page des notifications système"""
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(
        Notification.created_at.desc()
    ).limit(50).all()
    
    # Marquer comme lues
    for notification in notifications:
        if not notification.is_read:
            notification.is_read = True
    db.session.commit()
    
    return render_template('admin/notifications.html', notifications=notifications)


@app.route('/admin/logs-systeme')
@login_required
@admin_required
def admin_logs_systeme():
    """Page des logs système"""
    logs = SystemLog.query.order_by(SystemLog.created_at.desc()).limit(100).all()
    return render_template('admin/logs_systeme.html', logs=logs)


@app.route('/admin/sessions-utilisateurs')
@login_required
@admin_required
def admin_sessions_utilisateurs():
    """Page des sessions utilisateurs"""
    sessions = UserSession.query.order_by(UserSession.login_time.desc()).limit(50).all()
    return render_template('admin/sessions_utilisateurs.html', sessions=sessions)
# ------------------------------------------------------------
# FONCTIONS POUR LE PARAMÉTRAGE (AJOUTEZ À VOTRE app.py)
# ------------------------------------------------------------

def get_niveau_description(categorie, niveau):
    """Retourne la description d'un niveau spécifique"""
    try:
        param = ParametreEvaluation.query.filter_by(
            categorie=categorie, 
            niveau=niveau,
            est_actif=True
        ).first()
        
        if param and param.description_longue:
            return param.description_longue
    except:
        pass
    
    # Valeurs par défaut
    defaults = {
        'impact': {
            1: "Impact minime sur les objectifs - Pertes < 1% du CA",
            2: "Impact limité sur les objectifs - Pertes 1-5% CA",
            3: "Impact significatif sur les objectifs - Pertes 5-10% CA",
            4: "Impact majeur sur les objectifs - Pertes 10-20% CA",
            5: "Impact catastrophique sur les objectifs - Pertes > 20% CA"
        },
        'probabilite': {
            1: "Moins d'une fois tous les 5 ans - Probabilité < 5%",
            2: "Une fois tous les 1-2 ans - Probabilité 5-20%",
            3: "Plusieurs fois par an - Probabilité 20-50%",
            4: "Une fois par mois - Probabilité 50-80%",
            5: "Une fois par semaine ou plus - Probabilité > 80%"
        },
        'maitrise': {
            1: "Contrôles inexistants ou inefficaces - Aucune documentation",
            2: "Contrôles basiques - Couverture limitée - Documentation incomplète",
            3: "Contrôles standard - Couverture acceptable - Documentation de base",
            4: "Contrôles robustes - Couverture étendue - Documentation complète",
            5: "Contrôles optimisés - Couverture complète - Documentation exemplaire"
        }
    }
    
    return defaults.get(categorie, {}).get(niveau, "Description non disponible")


def get_niveau_nom_court(categorie, niveau):
    """Retourne le nom court d'un niveau"""
    try:
        param = ParametreEvaluation.query.filter_by(
            categorie=categorie, 
            niveau=niveau,
            est_actif=True
        ).first()
        
        if param:
            return param.nom_court
    except:
        pass
    
    # Valeurs par défaut
    defaults = {
        'impact': {1: 'Négligeable', 2: 'Mineur', 3: 'Modéré', 4: 'Important', 5: 'Critique'},
        'probabilite': {1: 'Très rare', 2: 'Rare', 3: 'Possible', 4: 'Probable', 5: 'Très probable'},
        'maitrise': {1: 'Insuffisant', 2: 'Partiel', 3: 'Adéquat', 4: 'Bon', 5: 'Excellent'}
    }
    
    return defaults.get(categorie, {}).get(niveau, f"Niveau {niveau}")


def get_niveau_couleur(categorie, niveau):
    """Retourne la couleur d'un niveau"""
    try:
        param = ParametreEvaluation.query.filter_by(
            categorie=categorie, 
            niveau=niveau,
            est_actif=True
        ).first()
        
        if param and param.couleur_hex:
            return param.couleur_hex
    except:
        pass
    
    # Couleurs par défaut (vert au rouge)
    couleurs = {
        'impact': ['#28a745', '#7ebf45', '#ffc107', '#fd7e14', '#dc3545'],
        'probabilite': ['#28a745', '#7ebf45', '#ffc107', '#fd7e14', '#dc3545'],
        'maitrise': ['#dc3545', '#fd7e14', '#ffc107', '#7ebf45', '#28a745'],  # Inversé
        'phase': {
            'phase1': '#007bff',
            'phase2': '#ffc107', 
            'phase3': '#28a745'
        }
    }
    
    if categorie == 'phase' and niveau in couleurs['phase']:
        return couleurs['phase'][niveau]
    
    if categorie in couleurs and 1 <= niveau <= 5:
        return couleurs[categorie][niveau - 1]
    
    return '#28a745'


def get_parametres_evaluation():
    """Retourne tous les paramètres d'évaluation"""
    return {
        'maitrise_inverse': True  # Pour l'inversion des couleurs de maîtrise
    }


# ------------------------------------------------------------
# AJOUTEZ CES LIGNES À LA FIN DE VOTRE app.py
# ------------------------------------------------------------

app.jinja_env.globals['get_niveau_description'] = get_niveau_description
app.jinja_env.globals['get_niveau_nom_court'] = get_niveau_nom_court
app.jinja_env.globals['get_niveau_couleur'] = get_niveau_couleur
app.jinja_env.globals['get_parametres_evaluation'] = get_parametres_evaluation

# Route archivage risque
@app.route('/risque/<int:id>/archiver', methods=['POST'])
@login_required
def archiver_risque(id):
    """Archiver un risque"""
    risque = Risque.query.get_or_404(id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            risque.created_by == current_user.id):
        flash('Vous n\'êtes pas autorisé à archiver ce risque', 'error')
        return redirect(url_for('detail_cartographie', id=risque.cartographie_id))
    
    # Formulaire d'archivage
    form = ArchiveRisqueForm()
    
    if request.method == 'POST':
        # Si un formulaire est soumis avec une raison
        if form.reason.data:
            raison = form.reason.data
        else:
            raison = 'Archivage manuel'
        
        # Archiver le risque
        risque.is_archived = True
        risque.archived_at = datetime.utcnow()
        risque.archived_by = current_user.id
        risque.archive_reason = raison
        
        db.session.commit()
        
        # 🔥 SYNCHRONISATION AUTOMATIQUE
        synchroniser_cartographie_apres_action(risque.cartographie_id, 'archivage_risque', current_user.id)
        declencher_mise_a_jour_risque(id, 'archivage', current_user.id, raison)
        
        flash('Risque archivé avec succès', 'success')
        return redirect(url_for('detail_cartographie', id=risque.cartographie_id))
    
    # Si GET, afficher le formulaire
    return render_template('cartographie/archiver_risque.html', form=form, risque=risque)



@app.route('/export/risques-excel/<int:cartographie_id>')
@login_required
def export_risques_excel(cartographie_id):
    """Export Excel complet des risques d'une cartographie - Version sans pandas"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
        import io
        from datetime import datetime
        
        # Récupérer la cartographie
        cartographie = Cartographie.query.get_or_404(cartographie_id)
        
        # Récupérer tous les risques NON ARCHIVÉS
        risques = Risque.query.filter_by(
            cartographie_id=cartographie_id,
            is_archived=False
        ).all()
        
        # Créer un workbook
        wb = Workbook()
        
        # Supprimer la feuille par défaut
        wb.remove(wb.active)
        
        # ============================================================================
        # FEUILLE 1 : DÉTAIL COMPLET DES RISQUES
        # ============================================================================
        ws_detail = wb.create_sheet("Détail Risques")
        
        # Titre principal
        ws_detail.merge_cells('A1:X1')
        ws_detail['A1'] = f"CARTOGRAPHIE DES RISQUES - {cartographie.nom.upper()}"
        ws_detail['A1'].font = Font(size=14, bold=True, color="FFFFFF")
        ws_detail['A1'].fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        ws_detail['A1'].alignment = Alignment(horizontal='center', vertical='center')
        
        # Informations de la cartographie
        ws_detail['A2'] = f"Direction : {cartographie.direction.nom if cartographie.direction else 'Non spécifiée'}"
        ws_detail['A3'] = f"Service : {cartographie.service.nom if cartographie.service else 'Non spécifié'}"
        ws_detail['A4'] = f"Date d'export : {datetime.now().strftime('%d/%m/%Y à %H:%M')}"
        ws_detail['A5'] = f"Nombre de risques : {len(risques)}"
        
        # En-têtes détaillés (commencer à la ligne 7)
        headers = [
            'Référence', 'Intitulé', 'Description', 'Catégorie', 'Type de risque',
            'Processus concerné', 'Cause racine', 'Conséquences',
            'Date création', 'Créé par',
            # Évaluation
            'Impact', 'Probabilité', 'Niveau de maîtrise', 'Score', 'Niveau de risque',
            'Date dernière évaluation', 'Évaluateur', 'Commentaire évaluation',
            # Informations complémentaires
            'KRI associé', 'Dernière mesure KRI', 'Statut KRI',
            'Priorité', 'Coût estimé', 'Date échéance'
        ]
        
        # Ajouter les en-têtes
        for col, header in enumerate(headers, 1):
            cell = ws_detail.cell(row=7, column=col)
            cell.value = header
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="34495E", end_color="34495E", fill_type="solid")
            cell.alignment = Alignment(horizontal='center')
            cell.border = Border(bottom=Side(style='thin'))
        
        # Couleurs pour les niveaux de risque
        couleur_faible = PatternFill(start_color="27AE60", end_color="27AE60", fill_type="solid")  # Vert
        couleur_moyen = PatternFill(start_color="F39C12", end_color="F39C12", fill_type="solid")   # Orange
        couleur_eleve = PatternFill(start_color="E74C3C", end_color="E74C3C", fill_type="solid")   # Rouge
        couleur_critique = PatternFill(start_color="8B0000", end_color="8B0000", fill_type="solid") # Rouge foncé
        couleur_non_evalue = PatternFill(start_color="95A5A6", end_color="95A5A6", fill_type="solid") # Gris
        
        # Remplir les données (commencer à la ligne 8)
        for row_idx, risque in enumerate(risques, 8):
            # ========== INFORMATIONS DE BASE ==========
            data_row = [
                risque.reference,
                risque.intitule,
                risque.description or '',
                risque.categorie or '',
                risque.type_risque or '',
                risque.processus_concerne or '',
                risque.cause_racine or '',
                risque.consequences or '',
                risque.created_at.strftime('%d/%m/%Y') if risque.created_at else '',
                risque.createur.username if risque.createur else ''
            ]
            
            # ========== ÉVALUATION ==========
            # Récupérer la dernière évaluation
            derniere_eval = EvaluationRisque.query.filter_by(
                risque_id=risque.id
            ).order_by(EvaluationRisque.created_at.desc()).first()
            
            if derniere_eval:
                # Calcul des valeurs finales selon la hiérarchie triphasée
                impact_final = (
                    derniere_eval.impact_conf 
                    if derniere_eval.impact_conf and derniere_eval.impact_conf > 0 
                    else derniere_eval.impact_val 
                    if derniere_eval.impact_val and derniere_eval.impact_val > 0 
                    else derniere_eval.impact_pre
                )
                
                probabilite_final = (
                    derniere_eval.probabilite_conf 
                    if derniere_eval.probabilite_conf and derniere_eval.probabilite_conf > 0 
                    else derniere_eval.probabilite_val 
                    if derniere_eval.probabilite_val and derniere_eval.probabilite_val > 0 
                    else derniere_eval.probabilite_pre
                )
                
                niveau_maitrise_final = (
                    derniere_eval.niveau_maitrise_conf 
                    if derniere_eval.niveau_maitrise_conf and derniere_eval.niveau_maitrise_conf > 0 
                    else derniere_eval.niveau_maitrise_val 
                    if derniere_eval.niveau_maitrise_val and derniere_eval.niveau_maitrise_val > 0 
                    else derniere_eval.niveau_maitrise_pre
                )
                
                # Calculer le score et niveau de risque
                if impact_final and probabilite_final:
                    score_final = impact_final * probabilite_final
                    niveau_final = calculer_niveau_risque(impact_final, probabilite_final)[0]
                else:
                    score_final = None
                    niveau_final = "À évaluer"
                
                # Compléter les données d'évaluation
                data_row.extend([
                    impact_final or "À évaluer",
                    probabilite_final or "À évaluer",
                    niveau_maitrise_final or "À évaluer",
                    score_final or "À évaluer",
                    niveau_final,
                    derniere_eval.created_at.strftime('%d/%m/%Y') if derniere_eval.created_at else '',
                    derniere_eval.evaluateur_final.username if derniere_eval.evaluateur_final else 
                        (derniere_eval.validateur.username if derniere_eval.validateur else 
                        (derniere_eval.referent_pre_evaluation.username if derniere_eval.referent_pre_evaluation else '')),
                    derniere_eval.commentaire_confirmation or 
                        derniere_eval.commentaire_validation or 
                        derniere_eval.commentaire_pre_evaluation or ''
                ])
            else:
                # Pas d'évaluation
                data_row.extend([
                    "À évaluer", "À évaluer", "À évaluer", "À évaluer", "À évaluer",
                    "", "", ""
                ])
            
            # ========== KRI ASSOCIÉ ==========
            kri = KRI.query.filter_by(risque_id=risque.id, est_actif=True).first()
            if kri:
                derniere_mesure = MesureKRI.query.filter_by(
                    kri_id=kri.id
                ).order_by(MesureKRI.date_mesure.desc()).first()
                
                data_row.extend([
                    kri.nom,
                    f"{derniere_mesure.valeur} {kri.unite_mesure}" if derniere_mesure else "Pas de mesure",
                    "Actif"
                ])
            else:
                data_row.extend(["", "", ""])
            
            # ========== CHAMPS PERSONNALISÉS ==========
            # Récupérer les champs personnalisés
            champs_personnalises = {}
            for champ in risque.champs_personnalises:
                champs_personnalises[champ.nom_technique] = champ.get_valeur()
            
            # Ajouter les champs personnalisés spécifiques
            data_row.extend([
                champs_personnalises.get('priorite', ''),
                champs_personnalises.get('cout_estime', ''),
                champs_personnalises.get('date_echeance', '') 
                if champs_personnalises.get('date_echeance') 
                else ''
            ])
            
            # ========== AJOUTER LA LIGNE AU WORKSHEET ==========
            for col, value in enumerate(data_row, 1):
                cell = ws_detail.cell(row=row_idx, column=col)
                cell.value = value
                
                # Mise en forme conditionnelle pour le niveau de risque (colonne O)
                if col == 15:  # Colonne "Niveau de risque"
                    if value == 'Faible':
                        cell.fill = couleur_faible
                        cell.font = Font(color="FFFFFF", bold=True)
                    elif value == 'Moyen':
                        cell.fill = couleur_moyen
                        cell.font = Font(color="FFFFFF", bold=True)
                    elif value == 'Élevé':
                        cell.fill = couleur_eleve
                        cell.font = Font(color="FFFFFF", bold=True)
                    elif value == 'Critique':
                        cell.fill = couleur_critique
                        cell.font = Font(color="FFFFFF", bold=True)
                    elif value == 'À évaluer' or value == 'Non évalué':
                        cell.fill = couleur_non_evalue
                        cell.font = Font(color="FFFFFF", bold=True)
                        cell.value = "À ÉVALUER"
                    cell.alignment = Alignment(horizontal='center')
                
                # Centrer les scores et valeurs numériques
                if col in [11, 12, 13, 14]:  # Impact, Probabilité, Maîtrise, Score
                    if isinstance(value, (int, float)):
                        cell.alignment = Alignment(horizontal='center')
                    elif value == "À évaluer":
                        cell.font = Font(color="FF0000", italic=True)
                        cell.alignment = Alignment(horizontal='center')
                
                # Mise en forme pour les champs manquants
                if value == "À évaluer":
                    cell.fill = PatternFill(start_color="FFEAA7", end_color="FFEAA7", fill_type="solid")
        
        # Ajuster les largeurs de colonnes
        column_widths = [15, 40, 50, 15, 15, 20, 30, 30, 12, 15, 
                        10, 12, 12, 10, 15, 12, 15, 30, 20, 15, 12, 12, 15, 12]
        for col, width in enumerate(column_widths, 1):
            ws_detail.column_dimensions[chr(64 + col)].width = width
        
        # ============================================================================
        # FEUILLE 2 : RISQUES À ÉVALUER
        # ============================================================================
        ws_a_evaluer = wb.create_sheet("Risques à évaluer")
        
        ws_a_evaluer.merge_cells('A1:F1')
        ws_a_evaluer['A1'] = "RISQUES À ÉVALUER"
        ws_a_evaluer['A1'].font = Font(size=14, bold=True, color="FFFFFF")
        ws_a_evaluer['A1'].fill = PatternFill(start_color="FF6B6B", end_color="FF6B6B", fill_type="solid")
        ws_a_evaluer['A1'].alignment = Alignment(horizontal='center')
        
        # Informations de la cartographie
        ws_a_evaluer['A2'] = f"Cartographie : {cartographie.nom}"
        ws_a_evaluer['A3'] = f"Nombre total de risques : {len(risques)}"
        
        # En-têtes (ligne 5)
        headers_a_evaluer = ['Référence', 'Intitulé', 'Catégorie', 'Date création', 'Créé par', 'Dernière évaluation']
        for col, header in enumerate(headers_a_evaluer, 1):
            cell = ws_a_evaluer.cell(row=5, column=col)
            cell.value = header
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="E74C3C", end_color="E74C3C", fill_type="solid")
            cell.alignment = Alignment(horizontal='center')
        
        # Récupérer les risques sans évaluation ou avec évaluation incomplète
        risques_a_evaluer = []
        for risque in risques:
            derniere_eval = EvaluationRisque.query.filter_by(
                risque_id=risque.id
            ).order_by(EvaluationRisque.created_at.desc()).first()
            
            doit_etre_evalue = False
            
            if not derniere_eval:
                doit_etre_evalue = True
            else:
                # Vérifier si l'évaluation est incomplète
                impact_final = (
                    derniere_eval.impact_conf or 
                    derniere_eval.impact_val or 
                    derniere_eval.impact_pre
                )
                probabilite_final = (
                    derniere_eval.probabilite_conf or 
                    derniere_eval.probabilite_val or 
                    derniere_eval.probabilite_pre
                )
                
                if not impact_final or not probabilite_final:
                    doit_etre_evalue = True
            
            if doit_etre_evalue:
                risques_a_evaluer.append({
                    'risque': risque,
                    'derniere_eval': derniere_eval,
                    'motif': "Pas d'évaluation" if not derniere_eval else "Évaluation incomplète"
                })
        
        # Ajouter les risques à évaluer (ligne 6)
        for row_idx, item in enumerate(risques_a_evaluer, 6):
            data = [
                item['risque'].reference,
                item['risque'].intitule,
                item['risque'].categorie or '',
                item['risque'].created_at.strftime('%d/%m/%Y') if item['risque'].created_at else '',
                item['risque'].createur.username if item['risque'].createur else '',
                item['derniere_eval'].created_at.strftime('%d/%m/%Y') if item['derniere_eval'] else 'Jamais'
            ]
            
            for col, value in enumerate(data, 1):
                cell = ws_a_evaluer.cell(row=row_idx, column=col)
                cell.value = value
                
                # Mettre en évidence
                cell.fill = PatternFill(start_color="FFEAA7", end_color="FFEAA7", fill_type="solid")
                if col == 6 and value == 'Jamais':
                    cell.font = Font(color="E74C3C", bold=True)
        
        if not risques_a_evaluer:
            cell = ws_a_evaluer.cell(row=6, column=1)
            cell.value = "✅ Tous les risques sont à jour !"
            cell.font = Font(color="27AE60", bold=True)
            ws_a_evaluer.merge_cells('A6:F6')
            cell.alignment = Alignment(horizontal='center')
        
        # Ajuster les largeurs
        for col in range(1, 7):
            ws_a_evaluer.column_dimensions[chr(64 + col)].width = 20
        
        # ============================================================================
        # FEUILLE 3 : TABLEAU DE BORDEAUX
        # ============================================================================
        ws_bordeaux = wb.create_sheet("Tableau de Bordeaux")
        
        ws_bordeaux.merge_cells('A1:D1')
        ws_bordeaux['A1'] = "TABLEAU DE BORDEAUX - CLASSEMENT DES RISQUES"
        ws_bordeaux['A1'].font = Font(size=14, bold=True, color="FFFFFF")
        ws_bordeaux['A1'].fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        ws_bordeaux['A1'].alignment = Alignment(horizontal='center')
        
        # Informations de la cartographie
        ws_bordeaux['A2'] = f"Cartographie : {cartographie.nom}"
        
        # Catégories du tableau de Bordeaux (ligne 4)
        categories = [
            ('ACTIONS PRIORITAIRES (Critiques)', couleur_critique),
            ('SURVEILLANCE RENFORCÉE (Élevés)', couleur_eleve),
            ('SURVEILLANCE COURANTE (Moyens)', couleur_moyen),
            ('ACTIONS LIMITÉES (Faibles)', couleur_faible)
        ]
        
        row_start = 4
        for cat_index, (categorie, couleur) in enumerate(categories):
            # En-tête de catégorie
            ws_bordeaux.merge_cells(f'A{row_start}:D{row_start}')
            cell = ws_bordeaux.cell(row=row_start, column=1)
            cell.value = categorie
            cell.fill = couleur
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal='center')
            
            # Sous-en-têtes (ligne suivante)
            headers_bordeaux = ['Référence', 'Intitulé', 'Score', 'Niveau']
            for col, header in enumerate(headers_bordeaux, 1):
                cell = ws_bordeaux.cell(row=row_start + 1, column=col)
                cell.value = header
                cell.font = Font(bold=True)
                cell.fill = PatternFill(start_color="ECF0F1", end_color="ECF0F1", fill_type="solid")
            
            # Récupérer les risques par niveau
            niveau = categorie.split('(')[1].replace(')', '').strip()
            risques_niveau = []
            
            for risque in risques:
                derniere_eval = EvaluationRisque.query.filter_by(
                    risque_id=risque.id
                ).order_by(EvaluationRisque.created_at.desc()).first()
                
                if derniere_eval and derniere_eval.niveau_risque == niveau:
                    risques_niveau.append({
                        'risque': risque,
                        'evaluation': derniere_eval
                    })
            
            # Trier par score décroissant
            risques_niveau.sort(key=lambda x: x['evaluation'].score_risque or 0, reverse=True)
            
            # Ajouter les risques (ligne suivante)
            for risk_idx, item in enumerate(risques_niveau, row_start + 2):
                data_risk = [
                    item['risque'].reference,
                    item['risque'].intitule[:50] + "..." if len(item['risque'].intitule) > 50 else item['risque'].intitule,
                    item['evaluation'].score_risque or 0,
                    item['evaluation'].niveau_risque or 'Non évalué'
                ]
                
                for col, value in enumerate(data_risk, 1):
                    cell = ws_bordeaux.cell(row=risk_idx, column=col)
                    cell.value = value
                    
                    # Appliquer la couleur pour la colonne niveau
                    if col == 4:
                        if value == 'Faible':
                            cell.fill = couleur_faible
                            cell.font = Font(color="FFFFFF", bold=True)
                        elif value == 'Moyen':
                            cell.fill = couleur_moyen
                            cell.font = Font(color="FFFFFF", bold=True)
                        elif value == 'Élevé':
                            cell.fill = couleur_eleve
                            cell.font = Font(color="FFFFFF", bold=True)
                        elif value == 'Critique':
                            cell.fill = couleur_critique
                            cell.font = Font(color="FFFFFF", bold=True)
            
            if not risques_niveau:
                # Aucun risque dans cette catégorie
                cell = ws_bordeaux.cell(row=row_start + 2, column=1)
                cell.value = "Aucun risque"
                cell.font = Font(italic=True, color="95A5A6")
                risk_idx = row_start + 2
            
            row_start = risk_idx + 3
        
        # Ajuster les largeurs
        ws_bordeaux.column_dimensions['A'].width = 15
        ws_bordeaux.column_dimensions['B'].width = 40
        ws_bordeaux.column_dimensions['C'].width = 10
        ws_bordeaux.column_dimensions['D'].width = 12
        
        # ============================================================================
        # FEUILLE 4 : STATISTIQUES
        # ============================================================================
        ws_stats = wb.create_sheet("Statistiques")
        
        ws_stats.merge_cells('A1:C1')
        ws_stats['A1'] = "STATISTIQUES DE LA CARTOGRAPHIE"
        ws_stats['A1'].font = Font(size=14, bold=True, color="FFFFFF")
        ws_stats['A1'].fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        ws_stats['A1'].alignment = Alignment(horizontal='center')
        
        # Informations de base (ligne 3)
        ws_stats['A3'] = f"Cartographie : {cartographie.nom}"
        ws_stats['A4'] = f"Direction : {cartographie.direction.nom if cartographie.direction else 'Non spécifiée'}"
        ws_stats['A5'] = f"Service : {cartographie.service.nom if cartographie.service else 'Non spécifié'}"
        ws_stats['A6'] = f"Nombre total de risques : {len(risques)}"
        ws_stats['A7'] = f"Date d'export : {datetime.now().strftime('%d/%m/%Y %H:%M')}"
        
        # Calcul des statistiques (ligne 9)
        row_start = 9
        
        # Distribution par niveau de risque
        ws_stats.cell(row=row_start, column=1, value="NIVEAU DE RISQUE")
        ws_stats.cell(row=row_start, column=2, value="NOMBRE")
        ws_stats.cell(row=row_start, column=3, value="POURCENTAGE")
        
        # Mise en forme de l'en-tête
        for col in [1, 2, 3]:
            cell = ws_stats.cell(row=row_start, column=col)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="34495E", end_color="34495E", fill_type="solid")
        
        niveaux = {'Critique': 0, 'Élevé': 0, 'Moyen': 0, 'Faible': 0, 'À évaluer': 0}
        for risque in risques:
            derniere_eval = EvaluationRisque.query.filter_by(
                risque_id=risque.id
            ).order_by(EvaluationRisque.created_at.desc()).first()
            
            if derniere_eval and derniere_eval.niveau_risque:
                niveau = derniere_eval.niveau_risque
                if niveau in niveaux:
                    niveaux[niveau] += 1
            else:
                niveaux['À évaluer'] += 1
        
        # Ajouter les statistiques de niveau (ligne 10+)
        for idx, (niveau, count) in enumerate(niveaux.items(), row_start + 1):
            ws_stats.cell(row=idx, column=1, value=niveau)
            ws_stats.cell(row=idx, column=2, value=count)
            
            # Calculer le pourcentage
            total = len(risques)
            pourcentage = (count / total * 100) if total > 0 else 0
            ws_stats.cell(row=idx, column=3, value=f"{pourcentage:.1f}%")
            
            # Mise en forme conditionnelle
            cell_niveau = ws_stats.cell(row=idx, column=1)
            if niveau == 'Critique':
                cell_niveau.fill = couleur_critique
                cell_niveau.font = Font(color="FFFFFF", bold=True)
            elif niveau == 'Élevé':
                cell_niveau.fill = couleur_eleve
                cell_niveau.font = Font(color="FFFFFF", bold=True)
            elif niveau == 'Moyen':
                cell_niveau.fill = couleur_moyen
                cell_niveau.font = Font(color="FFFFFF", bold=True)
            elif niveau == 'Faible':
                cell_niveau.fill = couleur_faible
                cell_niveau.font = Font(color="FFFFFF", bold=True)
            elif niveau == 'À évaluer':
                cell_niveau.fill = couleur_non_evalue
                cell_niveau.font = Font(color="FFFFFF", bold=True)
        
        # État des évaluations (après un saut de ligne)
        row_start = idx + 3
        ws_stats.cell(row=row_start, column=1, value="ÉTAT ÉVALUATION")
        ws_stats.cell(row=row_start, column=2, value="NOMBRE")
        ws_stats.cell(row=row_start, column=3, value="POURCENTAGE")
        
        # Mise en forme de l'en-tête
        for col in [1, 2, 3]:
            cell = ws_stats.cell(row=row_start, column=col)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="34495E", end_color="34495E", fill_type="solid")
        
        # Calculer les états d'évaluation
        eval_completes = 0
        eval_incompletes = 0
        sans_eval = 0
        
        for risque in risques:
            derniere_eval = EvaluationRisque.query.filter_by(
                risque_id=risque.id
            ).order_by(EvaluationRisque.created_at.desc()).first()
            
            if not derniere_eval:
                sans_eval += 1
            else:
                impact_final = (
                    derniere_eval.impact_conf or 
                    derniere_eval.impact_val or 
                    derniere_eval.impact_pre
                )
                probabilite_final = (
                    derniere_eval.probabilite_conf or 
                    derniere_eval.probabilite_val or 
                    derniere_eval.probabilite_pre
                )
                
                if impact_final and probabilite_final:
                    eval_completes += 1
                else:
                    eval_incompletes += 1
        
        # Ajouter les états d'évaluation
        stats_eval = [
            ('Évaluations complètes', eval_completes),
            ('Évaluations incomplètes', eval_incompletes),
            ('Sans évaluation', sans_eval)
        ]
        
        for idx, (label, count) in enumerate(stats_eval, row_start + 1):
            ws_stats.cell(row=idx, column=1, value=label)
            ws_stats.cell(row=idx, column=2, value=count)
            
            # Calculer le pourcentage
            total = len(risques)
            pourcentage = (count / total * 100) if total > 0 else 0
            ws_stats.cell(row=idx, column=3, value=f"{pourcentage:.1f}%")
        
        # Ajuster les largeurs
        ws_stats.column_dimensions['A'].width = 25
        ws_stats.column_dimensions['B'].width = 15
        ws_stats.column_dimensions['C'].width = 15
        
        # ============================================================================
        # SAUVEGARDE ET RETOUR DU FICHIER
        # ============================================================================
        # Sauvegarder dans un buffer
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        
        # Retourner le fichier Excel
        from flask import Response
        return Response(
            buffer.getvalue(),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename=risques_{cartographie.nom.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
            }
        )
        
    except Exception as e:
        print(f"Erreur détaillée export Excel: {str(e)}")
        import traceback
        traceback.print_exc()
        flash(f'Erreur lors de l\'export Excel: {str(e)}', 'error')
        return redirect(url_for('detail_cartographie', id=cartographie_id))
# Route restauration risque
# Modifiez votre route restaurer_risque pour désactiver CSRF
@app.route('/risque/<int:id>/restaurer', methods=['POST'])
@csrf.exempt  # <-- AJOUTEZ CETTE LIGNE
@login_required
def restaurer_risque(id):
    risque = Risque.query.get_or_404(id)
    
    if current_user.role != 'admin' and current_user.id != risque.archived_by:
        flash('Vous n\'êtes pas autorisé à restaurer ce risque', 'error')
        return redirect(url_for('risques_archives'))
    
    risque.is_archived = False
    risque.archived_at = None
    risque.archived_by = None
    risque.archive_reason = None
    
    db.session.commit()
    
    # 🔥 SYNCHRONISATION AUTOMATIQUE
    synchroniser_cartographie_apres_action(risque.cartographie_id, 'restauration_risque', current_user.id)
    declencher_mise_a_jour_risque(id, 'restauration', current_user.id)
    
    flash('Risque restauré avec succès', 'success')
    return redirect(url_for('risques_archives'))

# Faites de même pour la route de suppression
@app.route('/risque/<int:id>/supprimer-definitivement', methods=['POST'])
@csrf.exempt  # <-- AJOUTEZ CETTE LIGNE
@login_required
def supprimer_definitivement_risque(id):
    """Supprimer définitivement un risque archivé (admin seulement)"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('risques_archives'))
    
    risque = Risque.query.get_or_404(id)
    
    # Vérifier que le risque est bien archivé
    if not risque.is_archived:
        flash('Seuls les risques archivés peuvent être supprimés définitivement', 'error')
        return redirect(url_for('risques_archives'))
    
    cartographie_id = risque.cartographie_id
    
    # Supprimer les évaluations associées
    EvaluationRisque.query.filter_by(risque_id=id).delete()
    
    # Supprimer les KRI associés
    kri = KRI.query.filter_by(risque_id=id).first()
    if kri:
        MesureKRI.query.filter_by(kri_id=kri.id).delete()
        db.session.delete(kri)
    
    db.session.delete(risque)
    db.session.commit()
    flash('Risque supprimé définitivement avec succès', 'success')
    return redirect(url_for('risques_archives'))

@app.route('/risques/archives')
@csrf.exempt
@login_required
def risques_archives():
    """Page listant tous les risques archivés"""
    risques_archives = Risque.query.filter_by(is_archived=True).all()
    return render_template('cartographie/risques_archives.html', risques=risques_archives)


# ------------------------------------------------------------
# ROUTES DE PARAMÉTRAGE (Nouvelles routes)
# ------------------------------------------------------------

@app.route('/parametrage/risque', methods=['GET'])
@login_required
def parametrage_risque():
    """Page principale de paramétrage des fiches de risque"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    # Récupérer les configurations existantes
    champs = ConfigurationChampRisque.query.order_by('section', 'ordre_affichage').all()
    listes = ConfigurationListeDeroulante.query.order_by('nom_affichage').all()
    
    # Formulaires
    champ_form = ConfigurationChampForm()
    liste_form = ConfigurationListeForm()
    
    # Configuration fichiers
    config_fichiers = {
        'extensions': ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png', 'txt'],
        'taille_max_mo': 10,
        'categories': ['document', 'image', 'analyse', 'autre']
    }
    
    return render_template('admin/parametrage/parametrage_risque.html',
                         champs=champs,
                         listes=listes,
                         champ_form=champ_form,
                         liste_form=liste_form,
                         config_fichiers=config_fichiers)

@app.route('/parametrage/champ/ajouter', methods=['POST'])
@login_required
@csrf.exempt
def ajouter_champ_risque():
    """Ajouter un champ de risque"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    form = ConfigurationChampForm()
    
    if form.validate_on_submit():
        # Vérifier l'unicité du nom technique
        existing = ConfigurationChampRisque.query.filter_by(
            nom_technique=form.nom_technique.data
        ).first()
        
        if existing:
            flash('Ce nom technique existe déjà', 'error')
            return redirect(url_for('parametrage_champs'))
        
        # Parser les valeurs possibles
        valeurs_possibles = None
        if form.valeurs_possibles.data:
            valeurs_possibles = [v.strip() for v in form.valeurs_possibles.data.split('\n') if v.strip()]
        
        # Créer le champ
        champ = ConfigurationChampRisque(
            nom_technique=form.nom_technique.data,
            nom_affichage=form.nom_affichage.data,
            type_champ=form.type_champ.data,
            est_obligatoire=form.est_obligatoire.data,
            est_actif=form.est_actif.data,
            ordre_affichage=form.ordre_affichage.data,
            section=form.section.data,
            aide_texte=form.aide_texte.data,
            valeurs_possibles=valeurs_possibles,
            regex_validation=form.regex_validation.data
        )
        
        db.session.add(champ)
        db.session.commit()
        
        flash('Champ ajouté avec succès', 'success')
    
    return redirect(url_for('parametrage_champs'))

@app.route('/parametrage/champ/<int:champ_id>/editer', methods=['GET', 'POST'])
@login_required
@csrf.exempt
@admin_required
def editer_champ_risque(champ_id):
    """Éditer un champ personnalisé"""
    champ = ConfigurationChampRisque.query.get_or_404(champ_id)
    form = ConfigurationChampForm(obj=champ)
    
    # Préparer les valeurs possibles pour l'affichage dans le textarea
    if request.method == 'GET':
        if champ.valeurs_possibles:
            if isinstance(champ.valeurs_possibles, list):
                # Convertir la liste en chaîne séparée par des lignes
                form.valeurs_possibles.data = '\n'.join(champ.valeurs_possibles)
            elif isinstance(champ.valeurs_possibles, dict):
                # Pour les dict, on peut afficher les clés
                form.valeurs_possibles.data = '\n'.join(champ.valeurs_possibles.keys())
            else:
                form.valeurs_possibles.data = str(champ.valeurs_possibles)
    
    if form.validate_on_submit():
        champ.nom_technique = form.nom_technique.data
        champ.nom_affichage = form.nom_affichage.data
        champ.type_champ = form.type_champ.data
        champ.est_obligatoire = form.est_obligatoire.data
        champ.est_actif = form.est_actif.data
        champ.ordre_affichage = form.ordre_affichage.data
        champ.section = form.section.data
        champ.aide_texte = form.aide_texte.data
        champ.regex_validation = form.regex_validation.data
        
        # CORRECTION : Traitement correct des valeurs possibles
        valeurs_text = form.valeurs_possibles.data
        
        if valeurs_text:
            # Si c'est une chaîne, la diviser par lignes
            if isinstance(valeurs_text, str):
                valeurs_list = [v.strip() for v in valeurs_text.split('\n') if v.strip()]
                
                # Si c'est un champ select/multiselect/radio, créer un dict
                if form.type_champ.data in ['select', 'multiselect', 'radio']:
                    # Format: valeur:label ou juste valeur (label=valeur)
                    valeurs_dict = {}
                    for v in valeurs_list:
                        if ':' in v:
                            key, label = v.split(':', 1)
                            valeurs_dict[key.strip()] = label.strip()
                        else:
                            valeurs_dict[v] = v
                    champ.valeurs_possibles = valeurs_dict
                else:
                    # Pour les autres types, garder comme liste
                    champ.valeurs_possibles = valeurs_list
            else:
                # Si déjà une liste, la garder
                champ.valeurs_possibles = valeurs_text
        else:
            champ.valeurs_possibles = None
        
        db.session.commit()
        
        # Synchroniser les champs existants
        try:
            from utils import GestionnaireParametrage
            GestionnaireParametrage.synchroniser_modification_champ(champ)
        except Exception as e:
            print(f"⚠️ Erreur synchronisation champ: {e}")
        
        flash('Champ mis à jour avec succès.', 'success')
        return redirect(url_for('parametrage_champs'))
    
    return render_template('admin/parametrage/editer_champ.html', form=form, champ=champ)

@app.route('/parametrage/champ/<int:id>/supprimer', methods=['POST'])
@login_required
@admin_required
@csrf.exempt 
def supprimer_champ_risque(id):
    """Supprimer un champ de risque"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    champ = ConfigurationChampRisque.query.get_or_404(id)
    
    # Vérifier si le champ est utilisé
    champs_utilises = ChampPersonnaliseRisque.query.filter_by(
        nom_technique=champ.nom_technique
    ).count()
    
    if champs_utilises > 0:
        flash('Ce champ est utilisé dans des fiches de risque et ne peut pas être supprimé', 'error')
        return redirect(url_for('parametrage_risque'))
    
    db.session.delete(champ)
    db.session.commit()
    
    # Journaliser l'action
    log_activity(current_user.id, 'suppression', 
                f'Suppression du champ {champ.nom_technique}', 
                'configuration_champ', champ.id)
    
    flash('Champ supprimé avec succès', 'success')
    return redirect(url_for('parametrage_risque'))

@app.route('/parametrage/liste/ajouter', methods=['POST'])
@login_required
def ajouter_liste_deroulante():
    """Ajouter une liste déroulante"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    form = ConfigurationListeForm()
    
    if form.validate_on_submit():
        # Parser les valeurs
        valeurs = []
        for ligne in form.valeurs.data.split('\n'):
            ligne = ligne.strip()
            if ligne:
                if '|' in ligne:
                    valeur, label = ligne.split('|', 1)
                    valeurs.append({'valeur': valeur.strip(), 'label': label.strip()})
                else:
                    valeurs.append({'valeur': ligne, 'label': ligne})
        
        # Parser les valeurs par défaut
        valeurs_par_defaut = None
        if form.valeurs_par_defaut.data:
            valeurs_par_defaut = [v.strip() for v in form.valeurs_par_defaut.data.split('\n') if v.strip()]
        
        # Créer la liste
        liste = ConfigurationListeDeroulante(
            nom_technique=form.nom_technique.data,
            nom_affichage=form.nom_affichage.data,
            est_multiple=form.est_multiple.data,
            valeurs=valeurs,
            valeurs_par_defaut=valeurs_par_defaut,
            est_actif=form.est_actif.data
        )
        
        db.session.add(liste)
        db.session.commit()
        
        flash('Liste déroulante ajoutée avec succès', 'success')
    
    return redirect(url_for('parametrage_listes'))




# Routes pour la configuration des fichiers
@app.route('/parametrage/fichiers/configurer', methods=['POST'])
@login_required
def configurer_types_fichiers():
    """Configurer les types de fichiers"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    extensions = request.form.get('extensions', '').split(',')
    extensions = [ext.strip().lower() for ext in extensions if ext.strip()]
    
    taille_max = int(request.form.get('taille_max', 10))
    
    # Mettre à jour la configuration (à adapter selon votre système de configuration)
    app.config['ALLOWED_EXTENSIONS'] = set(extensions)
    app.config['MAX_CONTENT_LENGTH'] = taille_max * 1024 * 1024
    
    flash('Configuration des fichiers mise à jour', 'success')
    return redirect(url_for('parametrage_fichiers'))


# Route pour réorganiser les champs
@app.route('/parametrage/champs/reorganiser', methods=['POST'])
@login_required
def reorganiser_champs():
    """Réorganiser les champs par glisser-déposer"""
    if not current_user.has_permission('can_manage_settings'):
        return jsonify({'success': False, 'error': 'Accès non autorisé'}), 403
    
    try:
        data = request.get_json()
        order = data.get('order', [])
        section = data.get('section', 'general')
        
        # Mettre à jour l'ordre d'affichage
        for index, champ_id in enumerate(order):
            champ = ConfigurationChampRisque.query.get(int(champ_id))
            if champ and champ.section == section:
                champ.ordre_affichage = index
                db.session.add(champ)
        
        db.session.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500




@app.route('/parametrage/categorie/supprimer', methods=['POST'])
@login_required
def supprimer_categorie_fichier():
    """Supprimer une catégorie de fichier"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    categorie = request.form.get('categorie', '').strip()
    
    if categorie:
        # Supprimer la catégorie (à adapter selon votre système)
        flash(f'Catégorie "{categorie}" supprimée', 'success')
    
    return redirect(url_for('parametrage_fichiers'))

@app.route('/parametrage/categorie/ajouter', methods=['POST'])
@login_required
@csrf.exempt
@admin_required
def ajouter_categorie_fichier():
    """Ajouter une catégorie de fichier"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    categorie = request.form.get('categorie', '').strip()
    
    if categorie:
        # Ajouter la catégorie (à adapter selon votre système)
        flash(f'Catégorie "{categorie}" ajoutée', 'success')
    
    return redirect(url_for('parametrage_fichiers'))


@app.route('/parametrage/liste/<int:id>/options')
@login_required
def get_options_liste(id):
    """Récupérer les options d'une liste déroulante (API)"""
    liste = ConfigurationListeDeroulante.query.get_or_404(id)
    
    options = []
    for item in liste.valeurs:
        options.append([item.get('valeur'), item.get('label', item.get('valeur'))])
    
    return jsonify(options)

@app.route('/parametrage/champ/<int:id>/configuration')
@login_required
def get_configuration_champ(id):
    """API pour récupérer la configuration d'un champ (AJAX)"""
    config = ConfigurationChampRisque.query.get_or_404(id)
    
    return jsonify({
        'type_champ': config.type_champ,
        'aide_texte': config.aide_texte,
        'valeurs_possibles': config.valeurs_possibles,
        'est_obligatoire': config.est_obligatoire,
        'section': config.section
    })



# ------------------------------------------------------------
# ROUTES POUR LES CHAMPS PERSONNALISÉS
# ------------------------------------------------------------

@app.route('/risque/<int:risque_id>/champ/ajouter', methods=['POST'])
@login_required
def ajouter_champ_personnalise(risque_id):
    """Ajouter un champ personnalisé à un risque"""
    risque = Risque.query.get_or_404(risque_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            risque.created_by == current_user.id):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    champ_config_id = request.form.get('champ_config_id')
    valeur = request.form.get('valeur')
    
    if not champ_config_id:
        flash('Veuillez sélectionner un champ', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    # Récupérer la configuration
    config = ConfigurationChampRisque.query.get(champ_config_id)
    if not config:
        flash('Configuration de champ non trouvée', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    # Vérifier si le champ existe déjà
    existing = ChampPersonnaliseRisque.query.filter_by(
        risque_id=risque_id,
        nom_technique=config.nom_technique
    ).first()
    
    if existing:
        # Mettre à jour la valeur existante
        existing.set_valeur(valeur)
        action = 'modification'
        message = 'Champ mis à jour'
    else:
        # Créer un nouveau champ
        champ = ChampPersonnaliseRisque(
            risque_id=risque_id,
            nom_technique=config.nom_technique
        )
        champ.set_valeur(valeur)
        db.session.add(champ)
        action = 'creation'
        message = 'Champ ajouté'
    
    db.session.commit()
    
    # 🔥 SYNCHRONISATION AUTOMATIQUE
    declencher_mise_a_jour_risque(risque_id, f'champ_personnalise_{action}', current_user.id, {
        'champ': config.nom_technique,
        'valeur': valeur
    })
    
    # Journaliser l'action
    log_activity(current_user.id, action, 
                f'{message} du champ {config.nom_technique} pour risque {risque.reference}', 
                'risque', risque_id)
    
    flash(message, 'success')
    return redirect(url_for('detail_risque', id=risque_id))

@app.route('/risque/champ/<int:id>/editer', methods=['GET'])
@login_required
def get_form_edition_champ(id):
    """Récupérer le formulaire d'édition d'un champ (pour modal AJAX)"""
    champ = ChampPersonnaliseRisque.query.get_or_404(id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            champ.risque.created_by == current_user.id):
        return jsonify({'error': 'Accès non autorisé'}), 403
    
    # Récupérer la configuration
    config = ConfigurationChampRisque.query.filter_by(
        nom_technique=champ.nom_technique
    ).first()
    
    valeur = champ.get_valeur()
    
    # Générer le formulaire selon le type
    html = f'''
    <form method="POST" action="/risque/champ/{id}/modifier">
        <input type="hidden" name="csrf_token" value="{{{{ csrf_token() }}}}">
        
        <div class="mb-3">
            <label class="form-label fw-bold">{config.nom_affichage if config else champ.nom_technique}</label>
    '''
    
    if config:
        if config.type_champ == 'texte':
            valeur_str = valeur or ''
            html += f'<input type="text" class="form-control" name="valeur" value="{valeur_str}">'
        elif config.type_champ == 'textarea':
            valeur_str = valeur or ''
            html += f'<textarea class="form-control" name="valeur" rows="4">{valeur_str}</textarea>'
        elif config.type_champ == 'select':
            html += f'<select class="form-select" name="valeur">'
            if config.valeurs_possibles:
                for option in config.valeurs_possibles:
                    selected = 'selected' if valeur == option else ''
                    html += f'<option value="{option}" {selected}>{option}</option>'
            html += '</select>'
        elif config.type_champ == 'checkbox':
            checked = 'checked' if valeur else ''
            html += f'<div class="form-check"><input type="checkbox" class="form-check-input" name="valeur" value="true" {checked}></div>'
        elif config.type_champ == 'date':
            date_str = valeur.strftime('%Y-%m-%d') if valeur else ''
            html += f'<input type="date" class="form-control" name="valeur" value="{date_str}">'
        elif config.type_champ == 'multiselect':
            html += f'<select class="form-select" name="valeur" multiple size="4">'
            if config.valeurs_possibles:
                for option in config.valeurs_possibles:
                    selected = 'selected' if valeur and option in valeur else ''
                    html += f'<option value="{option}" {selected}>{option}</option>'
            html += '</select>'
            html += '<small class="form-text text-muted">Maintenez Ctrl (Cmd sur Mac) pour sélectionner plusieurs valeurs</small>'
    else:
        # Configuration par défaut pour les champs non configurés
        valeur_str = valeur or ''
        html += f'<input type="text" class="form-control" name="valeur" value="{valeur_str}">'
    
    html += '''
        </div>
        <div class="d-flex justify-content-between">
            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Annuler</button>
            <button type="submit" class="btn btn-primary">Enregistrer</button>
        </div>
    </form>
    '''
    
    return html

@app.route('/risque/champ/<int:id>/modifier', methods=['POST'])
@csrf.exempt
@login_required
def modifier_champ_personnalise(id):
    """Modifier un champ personnalisé"""
    champ = ChampPersonnaliseRisque.query.get_or_404(id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            champ.risque.created_by == current_user.id):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('detail_risque', id=champ.risque_id))
    
    valeur = request.form.get('valeur')
    
    # Gestion spéciale pour les checkbox
    if valeur == 'true':
        valeur = True
    elif valeur == 'false':
        valeur = False
    # Gestion spéciale pour les multiselect
    elif isinstance(valeur, str) and valeur.startswith('[') and valeur.endswith(']'):
        try:
            import json
            valeur = json.loads(valeur)
        except:
            valeur = [valeur]
    
    ancienne_valeur = champ.get_valeur()
    champ.set_valeur(valeur)
    db.session.commit()
    
    # 🔥 SYNCHRONISATION AUTOMATIQUE
    declencher_mise_a_jour_risque(champ.risque_id, 'champ_personnalise_modifie', current_user.id, {
        'champ': champ.nom_technique,
        'ancienne_valeur': ancienne_valeur,
        'nouvelle_valeur': valeur
    })
    
    # Journaliser l'action
    log_activity(current_user.id, 'modification', 
                f'Modification du champ {champ.nom_technique} pour risque {champ.risque.reference}', 
                'risque', champ.risque_id)
    
    flash('Champ modifié avec succès', 'success')
    return redirect(url_for('detail_risque', id=champ.risque_id))


# ------------------------------------------------------------
# ROUTES POUR LES FICHIERS
# ------------------------------------------------------------

@app.route('/risque/<int:risque_id>/fichier/ajouter', methods=['POST'])
@login_required
def ajouter_fichier_risque(risque_id):
    """Ajouter un fichier à un risque"""
    risque = Risque.query.get_or_404(risque_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            risque.created_by == current_user.id):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    if 'fichier' not in request.files:
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    fichier = request.files['fichier']
    
    if fichier.filename == '':
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    # Vérifier l'extension
    allowed_extensions = app.config['ALLOWED_EXTENSIONS']
    if '.' in fichier.filename:
        extension = fichier.filename.rsplit('.', 1)[1].lower()
        if extension not in allowed_extensions:
            flash(f'Extension non autorisée: {extension}. Formats autorisés: {", ".join(allowed_extensions)}', 'error')
            return redirect(url_for('detail_risque', id=risque_id))
    
    # Vérifier la taille (max 10Mo par défaut)
    max_size = 10 * 1024 * 1024  # 10Mo en octets
    fichier.seek(0, 2)  # Aller à la fin du fichier
    size = fichier.tell()
    fichier.seek(0)  # Retourner au début
    
    if size > max_size:
        flash(f'Fichier trop volumineux ({size/1024/1024:.2f} Mo). Maximum: 10 Mo', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    # Sauvegarder le fichier
    nom_fichier = secure_filename(fichier.filename)
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    nom_unique = f"{timestamp}_{nom_fichier}"
    
    dossier = os.path.join(app.config['UPLOAD_FOLDER_RISQUES'], str(risque_id))
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, nom_unique)
    
    fichier.save(chemin)
    
    # Enregistrer en base
    fichier_db = FichierRisque(
        risque_id=risque_id,
        nom_fichier=nom_fichier,
        chemin_fichier=chemin,
        type_fichier=fichier.content_type,
        taille=size,
        categorie=request.form.get('categorie', 'document'),
        description=request.form.get('description', ''),
        uploaded_by=current_user.id
    )
    
    db.session.add(fichier_db)
    db.session.commit()
    
    # 🔥 SYNCHRONISATION AUTOMATIQUE
    declencher_mise_a_jour_risque(risque_id, 'fichier_ajoute', current_user.id, {
        'fichier': nom_fichier,
        'categorie': request.form.get('categorie', 'document')
    })
    
    # Journaliser l'action
    log_activity(current_user.id, 'creation', 
                f'Ajout du fichier {nom_fichier} au risque {risque.reference}', 
                'risque', risque_id)
    
    flash('Fichier ajouté avec succès', 'success')
    return redirect(url_for('detail_risque', id=risque_id))

@app.route('/risque/fichier/<int:id>/telecharger')
@login_required
def telecharger_fichier_risque(id):
    """Télécharger un fichier attaché à un risque"""
    fichier = FichierRisque.query.get_or_404(id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            fichier.risque.created_by == current_user.id or
            current_user.id == fichier.uploaded_by):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    # Journaliser le téléchargement
    log_activity(current_user.id, 'consultation', 
                f'Téléchargement du fichier {fichier.nom_fichier} du risque {fichier.risque.reference}', 
                'risque', fichier.risque_id)
    
    return send_file(fichier.chemin_fichier, 
                    as_attachment=True, 
                    download_name=fichier.nom_fichier)
@app.route('/risque/fichier/<int:id>/supprimer', methods=['POST'])
@login_required
@csrf.exempt
def supprimer_fichier_risque(id):
    """Supprimer un fichier attaché à un risque"""
    print(f"🔍 DEBUG: Route supprimer_fichier_risque appelée avec id={id}")
    
    fichier = FichierRisque.query.get_or_404(id)
    risque_id = fichier.risque_id
    
    print(f"🔍 DEBUG: Fichier {fichier.nom_fichier} trouvé pour risque {risque_id}")
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            fichier.risque.created_by == current_user.id or
            current_user.id == fichier.uploaded_by):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    try:
        # Supprimer le fichier physique
        if os.path.exists(fichier.chemin_fichier):
            os.remove(fichier.chemin_fichier)
            print(f"🔍 DEBUG: Fichier physique supprimé: {fichier.chemin_fichier}")
        
        # Journaliser l'action avant suppression
        log_activity(current_user.id, 'suppression_fichier', 
                    f'Suppression du fichier {fichier.nom_fichier} du risque {fichier.risque.reference}', 
                    'fichier_risque', id)
        
        # Supprimer l'enregistrement en base
        db.session.delete(fichier)
        db.session.commit()
        
        print(f"🔍 DEBUG: Enregistrement base supprimé avec succès")
        
        # Synchronisation automatique
        try:
            declencher_mise_a_jour_risque(risque_id, 'fichier_supprime', current_user.id, {
                'fichier': fichier.nom_fichier
            })
        except Exception as e:
            print(f"⚠️ Erreur synchronisation: {e}")
        
        flash('Fichier supprimé avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur suppression: {e}")
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('detail_risque', id=risque_id))


# ========================
# ROUTES D'EXPORT/IMPORT
# ========================

@app.route('/parametrage/export', methods=['POST'])
@login_required
def exporter_configuration():
    """Exporter la configuration au format JSON"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    data = {
        'export_date': datetime.utcnow().isoformat(),
        'version': '1.0',
        'configuration': {}
    }
    
    if request.form.get('export_champs'):
        champs = ConfigurationChampRisque.query.all()
        data['configuration']['champs'] = [
            {
                'nom_technique': c.nom_technique,
                'nom_affichage': c.nom_affichage,
                'type_champ': c.type_champ,
                'est_obligatoire': c.est_obligatoire,
                'est_actif': c.est_actif,
                'ordre_affichage': c.ordre_affichage,
                'section': c.section,
                'aide_texte': c.aide_texte,
                'valeurs_possibles': c.valeurs_possibles,
                'regex_validation': c.regex_validation
            }
            for c in champs
        ]
    
    if request.form.get('export_listes'):
        listes = ConfigurationListeDeroulante.query.all()
        data['configuration']['listes'] = [
            {
                'nom_technique': l.nom_technique,
                'nom_affichage': l.nom_affichage,
                'est_multiple': l.est_multiple,
                'valeurs': l.valeurs,
                'valeurs_par_defaut': l.valeurs_par_defaut,
                'est_actif': l.est_actif
            }
            for l in listes
        ]
    
    # Créer un fichier JSON temporaire
    import tempfile
    import json as json_module
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json_module.dump(data, f, indent=2, ensure_ascii=False)
        temp_path = f.name
    
    # Envoyer le fichier
    return send_file(temp_path, 
                    as_attachment=True, 
                    download_name=f'configuration_risque_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.json')
@app.route('/risque/<int:id>/exporter')
@login_required
def exporter_risque(id):
    """Exporter un risque spécifique au format PDF ou Excel"""
    risque = Risque.query.get_or_404(id)
    
    if not current_user.has_permission('can_export_data'):
        flash('Vous n\'avez pas la permission d\'exporter des données', 'error')
        return redirect(url_for('detail_risque', id=id))
    
    # Logique d'export ici
    # Pour l'instant, rediriger vers la page d'export générale
    flash('Fonction d\'export spécifique en développement', 'info')
    return redirect(url_for('detail_risque', id=id))

@app.route('/parametrage/import', methods=['POST'])
@login_required
def importer_configuration():
    """Importer une configuration depuis un fichier JSON"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    if 'fichier_config' not in request.files:
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('parametrage_risque'))
    
    fichier = request.files['fichier_config']
    mode_import = request.form.get('mode_import', 'fusion')
    
    if fichier.filename == '':
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('parametrage_risque'))
    
    try:
        import json as json_module
        data = json_module.load(fichier)
        
        if mode_import == 'remplacer':
            # Supprimer les configurations existantes
            ConfigurationChampRisque.query.delete()
            ConfigurationListeDeroulante.query.delete()
        
        # Importer les champs
        if 'champs' in data.get('configuration', {}):
            for champ_data in data['configuration']['champs']:
                existing = ConfigurationChampRisque.query.filter_by(
                    nom_technique=champ_data['nom_technique']
                ).first()
                
                if existing and mode_import == 'fusion':
                    # Mettre à jour l'existant
                    existing.nom_affichage = champ_data['nom_affichage']
                    existing.type_champ = champ_data['type_champ']
                    existing.est_obligatoire = champ_data['est_obligatoire']
                    existing.est_actif = champ_data['est_actif']
                    existing.ordre_affichage = champ_data['ordre_affichage']
                    existing.section = champ_data['section']
                    existing.aide_texte = champ_data['aide_texte']
                    existing.valeurs_possibles = champ_data['valeurs_possibles']
                    existing.regex_validation = champ_data['regex_validation']
                else:
                    # Créer un nouveau champ
                    champ = ConfigurationChampRisque(**champ_data)
                    db.session.add(champ)
        
        # Importer les listes
        if 'listes' in data.get('configuration', {}):
            for liste_data in data['configuration']['listes']:
                existing = ConfigurationListeDeroulante.query.filter_by(
                    nom_technique=liste_data['nom_technique']
                ).first()
                
                if existing and mode_import == 'fusion':
                    # Mettre à jour l'existant
                    existing.nom_affichage = liste_data['nom_affichage']
                    existing.est_multiple = liste_data['est_multiple']
                    existing.valeurs = liste_data['valeurs']
                    existing.valeurs_par_defaut = liste_data['valeurs_par_defaut']
                    existing.est_actif = liste_data['est_actif']
                else:
                    # Créer une nouvelle liste
                    liste = ConfigurationListeDeroulante(**liste_data)
                    db.session.add(liste)
        
        db.session.commit()
        flash('Configuration importée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'import: {str(e)}', 'error')
    
    return redirect(url_for('parametrage_risque'))


# ========================
# FONCTIONS DE SYNCHRONISATION
# ========================

def synchroniser_configuration_champ(champ):
    """Synchroniser l'ajout d'un champ avec toutes les fiches de risque"""
    print(f"🔄 Synchronisation champ ajouté: {champ.nom_technique}")
    
    # Pour les champs obligatoires, créer des entrées vides pour tous les risques existants
    if champ.est_obligatoire and champ.est_actif:
        risques = Risque.query.filter_by(is_archived=False).all()
        
        for risque in risques:
            # Vérifier si le champ existe déjà
            existing = ChampPersonnaliseRisque.query.filter_by(
                risque_id=risque.id,
                nom_technique=champ.nom_technique
            ).first()
            
            if not existing:
                # Créer une entrée vide
                champ_perso = ChampPersonnaliseRisque(
                    risque_id=risque.id,
                    nom_technique=champ.nom_technique
                )
                champ_perso.set_valeur(champ.valeurs_possibles[0] if champ.valeurs_possibles else '')
                db.session.add(champ_perso)
        
        db.session.commit()
        print(f"✅ Champ ajouté à {len(risques)} risques existants")


def synchroniser_modification_champ(champ):
    """Synchroniser la modification d'un champ"""
    print(f"🔄 Synchronisation modification champ: {champ.nom_technique}")
    
    # Mettre à jour le nom d'affichage dans les logs d'activité si nécessaire
    # (implémentation spécifique selon vos besoins)


def declencher_mise_a_jour_risque(risque_id, action, utilisateur_id, donnees_supplementaires=None):
    """Déclencher une mise à jour automatique pour un risque"""
    risque = Risque.query.get(risque_id)
    if not risque:
        print(f"❌ Risque {risque_id} non trouvé pour mise à jour")
        return
    
    from flask import request
    import json  # Ajoutez cet import
    
    ip_address = None
    user_agent = None
    
    try:
        if request:
            ip_address = request.remote_addr
            user_agent = request.user_agent.string
    except RuntimeError:
        pass
    
    # CORRECTION : Convertir le dictionnaire en JSON string
    details_json = None
    if donnees_supplementaires:
        if isinstance(donnees_supplementaires, dict):
            details_json = json.dumps(donnees_supplementaires, ensure_ascii=False)
        elif isinstance(donnees_supplementaires, list):
            details_json = json.dumps(donnees_supplementaires, ensure_ascii=False)
        else:
            details_json = str(donnees_supplementaires)
    
    # Journaliser l'action
    journal = JournalActivite(
        utilisateur_id=utilisateur_id,
        action=action,
        details=details_json,  # CORRECTION : Utiliser JSON string au lieu de dict
        entite_type='risque',
        entite_id=risque_id,
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    db.session.add(journal)
    
    try:
        db.session.commit()
        print(f"📝 Activité journalisée: {action} pour risque {risque_id}")
    except Exception as e:
        db.session.rollback()  # IMPORTANT : Rollback en cas d'erreur
        print(f"❌ Erreur journalisation: {e}")
        # Continuer sans bloquer
    
    # Synchroniser les matrices si nécessaire
    actions_sync = [
        'champ_personnalise_ajoute', 'champ_personnalise_modifie',
        'fichier_ajoute', 'fichier_supprime', 'evaluation_modifiee',
        'kri_associe', 'kri_modifie', 'risque_modifie'
    ]
    
    if action in actions_sync:
        try:
            synchroniser_matrices_apres_modification(risque.cartographie_id)
        except Exception as e:
            print(f"⚠️ Erreur synchronisation matrices: {e}")


def synchroniser_matrices_apres_modification(cartographie_id):
    """Synchroniser les matrices après modification d'un risque"""
    try:
        # Import local pour éviter les dépendances circulaires
        from utils import synchroniser_matrices_apres_evaluation_triphase  # CORRECTION : changer le nom
        synchroniser_matrices_apres_evaluation_triphase(cartographie_id)  # CORRECTION : changer le nom
    except Exception as e:
        print(f"⚠️ Erreur synchronisation matrices: {e}")

# ============================================================================
# ROUTES API POUR L'ORGANIGRAMME FLUIDE - CORRIGÉES
# ============================================================================
@app.route('/api/processus/<int:processus_id>/etapes', methods=['POST'])
@login_required
def api_creer_etape_simple(processus_id):
    """Créer une étape - VERSION CORRIGÉE ET TESTÉE"""
    try:
        print(f"🆕 Création étape pour processus {processus_id}")
        
        # Vérifier que le processus existe
        processus = Processus.query.get_or_404(processus_id)
        
        # Récupérer les données JSON
        data = request.get_json()
        print(f"📨 Données reçues:", data)
        
        if not data:
            return jsonify({'success': False, 'error': 'Données JSON manquantes'}), 400
        
        # Validation des champs requis
        nom = data.get('nom', 'Nouvelle étape').strip()
        if not nom:
            return jsonify({'success': False, 'error': 'Le nom est requis'}), 400
        
        type_etape = data.get('type_etape', 'action')
        
        # Calculer l'ordre automatique
        derniere_etape = EtapeProcessus.query.filter_by(
            processus_id=processus_id
        ).order_by(EtapeProcessus.ordre.desc()).first()
        
        ordre = (derniere_etape.ordre + 1) if derniere_etape else 1
        
        # Positions par défaut selon le type
        positions_par_defaut = {
            'debut': (100, 100),
            'action': (300, 200),
            'decision': (500, 200),
            'risque': (300, 400),
            'controle': (500, 400),
            'fin': (700, 100)
        }
        
        position_x = data.get('position_x')
        position_y = data.get('position_y')
        
        if position_x is None or position_y is None:
            pos_defaut = positions_par_defaut.get(type_etape, (ordre * 200, 100))
            position_x = pos_defaut[0]
            position_y = pos_defaut[1]
        
        # Couleurs par défaut selon le type
        couleurs_par_defaut = {
            'debut': '#28a745',
            'action': '#007bff', 
            'decision': '#ffc107',
            'risque': '#dc3545',
            'controle': '#6f42c1',
            'fin': '#6c757d'
        }
        
        couleur = data.get('couleur', couleurs_par_defaut.get(type_etape, '#007bff'))
        
        # Créer l'étape
        etape = EtapeProcessus(
            processus_id=processus_id,
            ordre=ordre,
            nom=nom,
            description=data.get('description', ''),
            type_etape=type_etape,
            position_x=position_x,
            position_y=position_y,
            couleur=couleur,
            responsable_id=data.get('responsable_id')
        )
        
        db.session.add(etape)
        db.session.commit()
        
        print(f"✅ Étape créée: {etape.id} - {etape.nom} à ({etape.position_x}, {etape.position_y})")
        
        # Synchronisation
        synchroniser_organigramme_complet(processus_id)
        
        return jsonify({
            'success': True,
            'etape': {
                'id': etape.id,
                'nom': etape.nom,
                'type_etape': etape.type_etape,
                'description': etape.description,
                'position_x': etape.position_x,
                'position_y': etape.position_y,
                'couleur': etape.couleur,
                'ordre': etape.ordre
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur création étape: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/liens', methods=['POST'])
@login_required
def api_creer_lien_simple(processus_id):
    """Créer un lien - VERSION SIMPLIFIÉE"""
    try:
        print(f"🔗 Création lien pour processus {processus_id}")
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'Données manquantes'}), 400
        
        # Validation des champs requis
        source = data.get('source')
        cible = data.get('cible')
        
        if not source or not cible:
            return jsonify({'success': False, 'error': 'Source et cible requis'}), 400
        
        # Vérifier que les étapes existent
        etape_source = EtapeProcessus.query.get(int(source))
        etape_cible = EtapeProcessus.query.get(int(cible))
        
        if not etape_source or not etape_cible:
            return jsonify({'success': False, 'error': 'Étape source ou cible non trouvée'}), 404
        
        # Vérifier si le lien existe déjà
        lien_existant = LienProcessus.query.filter_by(
            processus_id=processus_id,
            etape_source_id=source,
            etape_cible_id=cible
        ).first()
        
        if lien_existant:
            return jsonify({
                'success': False, 
                'error': 'Ce lien existe déjà',
                'lien_id': lien_existant.id
            }), 400
        
        # Créer le lien
        lien = LienProcessus(
            processus_id=processus_id,
            etape_source_id=int(source),
            etape_cible_id=int(cible),
            type_lien=data.get('type', 'sequence'),
            label=data.get('label', '')
        )
        
        db.session.add(lien)
        db.session.commit()
        
        print(f"✅ Lien créé: {lien.id} ({source} → {cible})")
        
        # Synchronisation
        synchroniser_organigramme_complet(processus_id)
        
        return jsonify({
            'success': True,
            'lien': {
                'id': lien.id,
                'source': lien.etape_source_id,
                'cible': lien.etape_cible_id,
                'type': lien.type_lien,
                'label': lien.label
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur création lien: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/lignes', methods=['POST'])
@login_required
def api_creer_ligne(processus_id):
    """Créer une ligne d'organisation - CORRIGÉE"""
    try:
        data = request.get_json()
        
        ligne = LigneOrganisation(
            processus_id=processus_id,
            type_ligne=data.get('type', 'verticale'),
            position_x=data.get('x', 0),
            position_y=data.get('y', 100),
            couleur=data.get('couleur', '#6c757d'),
            epaisseur=data.get('epaisseur', 2),
            style=data.get('style', 'solid')
        )
        
        db.session.add(ligne)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'ligne': {
                'id': ligne.id,
                'type': ligne.type_ligne,
                'x': ligne.position_x,
                'y': ligne.position_y,
                'couleur': ligne.couleur,
                'epaisseur': ligne.epaisseur,
                'style': ligne.style
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/titres', methods=['POST'])
@login_required
def api_creer_titre(processus_id):
    """Créer un titre d'organisation - CORRIGÉE"""
    try:
        data = request.get_json()
        
        titre = TitreOrganisation(
            processus_id=processus_id,
            texte=data.get('texte', 'Nouveau titre'),
            position_x=data.get('x', 100),
            position_y=data.get('y', 100),
            couleur=data.get('couleur', '#000000'),
            taille_police=data.get('taille', 20),
            gras=data.get('gras', False),
            italique=data.get('italique', False)
        )
        
        db.session.add(titre)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'titre': {
                'id': titre.id,
                'texte': titre.texte,
                'x': titre.position_x,
                'y': titre.position_y,
                'couleur': titre.couleur,
                'taille': titre.taille_police,
                'gras': titre.gras,
                'italique': titre.italique
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
# ============================================================================
# ROUTES CORRIGÉES POUR LES CONNEXIONS ET ORGANIGRAMME
# ============================================================================

@app.route('/api/processus/<int:processus_id>/lien/existe', methods=['POST'])
@login_required
def api_verifier_lien_existe(processus_id):
    """Vérifier si un lien existe déjà entre deux étapes - CORRIGÉE"""
    try:
        data = request.get_json()
        source_id = data.get('source')
        cible_id = data.get('cible')
        
        print(f"🔍 Vérification lien: {source_id} -> {cible_id}")
        
        if not source_id or not cible_id:
            return jsonify({'success': False, 'error': 'Source et cible requis'}), 400
        
        # Convertir en entiers
        source_id = int(source_id)
        cible_id = int(cible_id)
        
        lien_existant = LienProcessus.query.filter_by(
            processus_id=processus_id,
            etape_source_id=source_id,
            etape_cible_id=cible_id
        ).first()
        
        existe = lien_existant is not None
        print(f"✅ Lien existe: {existe}")
        
        return jsonify({
            'success': True,
            'existe': existe,
            'lien_id': lien_existant.id if lien_existant else None
        })
        
    except Exception as e:
        print(f"❌ Erreur vérification lien: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/lignes', methods=['GET', 'POST'])
@login_required
def api_lignes_processus(processus_id):
    """API pour gérer les lignes d'organisation - CORRIGÉE"""
    try:
        if request.method == 'GET':
            # Récupérer les lignes existantes
            lignes = LigneOrganisation.query.filter_by(processus_id=processus_id).all()
            return jsonify({
                'success': True,
                'lignes': [{
                    'id': l.id,
                    'type': l.type_ligne,
                    'x': l.position_x,
                    'y': l.position_y,
                    'couleur': l.couleur,
                    'epaisseur': l.epaisseur,
                    'style': l.style
                } for l in lignes]
            })
        
        elif request.method == 'POST':
            data = request.get_json()
            
            # Créer une nouvelle ligne
            ligne = LigneOrganisation(
                processus_id=processus_id,
                type_ligne=data.get('type', 'horizontale'),
                position_x=data.get('x', 0),
                position_y=data.get('y', 100),
                couleur=data.get('couleur', '#6c757d'),
                epaisseur=data.get('epaisseur', 2),
                style=data.get('style', 'solid')
            )
            
            db.session.add(ligne)
            db.session.commit()
            
            return jsonify({
                'success': True,
                'ligne': {
                    'id': ligne.id,
                    'type': ligne.type_ligne,
                    'x': ligne.position_x,
                    'y': ligne.position_y,
                    'couleur': ligne.couleur,
                    'epaisseur': ligne.epaisseur,
                    'style': ligne.style
                }
            })
            
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur API lignes: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/titres', methods=['GET', 'POST'])
@login_required
def api_titres_processus(processus_id):
    """API pour gérer les titres d'organisation - CORRIGÉE"""
    try:
        if request.method == 'GET':
            # Récupérer les titres existants
            titres = TitreOrganisation.query.filter_by(processus_id=processus_id).all()
            return jsonify({
                'success': True,
                'titres': [{
                    'id': t.id,
                    'texte': t.texte,
                    'x': t.position_x,
                    'y': t.position_y,
                    'couleur': t.couleur,
                    'taille': t.taille_police,
                    'gras': t.gras,
                    'italique': t.italique
                } for t in titres]
            })
        
        elif request.method == 'POST':
            data = request.get_json()
            
            # Créer un nouveau titre
            titre = TitreOrganisation(
                processus_id=processus_id,
                texte=data.get('texte', 'Nouveau titre'),
                position_x=data.get('x', 100),
                position_y=data.get('y', 100),
                couleur=data.get('couleur', '#000000'),
                taille_police=data.get('taille', 20),
                gras=data.get('gras', False),
                italique=data.get('italique', False)
            )
            
            db.session.add(titre)
            db.session.commit()
            
            return jsonify({
                'success': True,
                'titre': {
                    'id': titre.id,
                    'texte': titre.texte,
                    'x': titre.position_x,
                    'y': titre.position_y,
                    'couleur': titre.couleur,
                    'taille': titre.taille_police,
                    'gras': titre.gras,
                    'italique': titre.italique
                }
            })
            
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur API titres: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# Route pour créer un label de lien
@app.route('/api/lien/<int:lien_id>/label', methods=['PUT'])
@login_required
def api_mettre_a_jour_label_lien(lien_id):
    """Mettre à jour le label d'un lien - CORRIGÉE"""
    try:
        data = request.get_json()
        lien = LienProcessus.query.get_or_404(lien_id)
        
        lien.label = data.get('label', '')
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# Route pour supprimer un lien
@app.route('/api/etape/<int:etape_id>', methods=['DELETE'])
@login_required
def api_supprimer_etape(etape_id):
    """Supprimer une étape - VERSION UNIQUE"""
    try:
        etape = EtapeProcessus.query.get_or_404(etape_id)
        processus_id = etape.processus_id
        
        print(f"🗑️ Suppression étape {etape_id}")
        
        # Supprimer les liens associés
        LienProcessus.query.filter(
            (LienProcessus.etape_source_id == etape_id) | 
            (LienProcessus.etape_cible_id == etape_id)
        ).delete()
        
        db.session.delete(etape)
        db.session.commit()
        
        # Synchronisation
        synchroniser_organigramme_complet(processus_id)
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur suppression étape: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

    

@app.route('/risque/<int:id>/supprimer', methods=['POST'])
@login_required
def supprimer_risque(id):
    """Supprimer un risque (uniquement s'il n'a pas d'évaluations)"""
    risque = Risque.query.get_or_404(id)
    
    # Vérifier les permissions
    if current_user.id != risque.created_by and current_user.role != 'admin':
        flash('Vous n\'êtes pas autorisé à supprimer ce risque', 'error')
        return redirect(url_for('detail_risque', id=id))
    
    # Vérifier s'il y a des évaluations associées
    if risque.evaluations:
        flash('Impossible de supprimer ce risque car il a des évaluations associées. Archivez-le à la place.', 'error')
        return redirect(url_for('detail_risque', id=id))
    
    cartographie_id = risque.cartographie_id
    
    # Supprimer les KRI associés s'ils existent
    kri = KRI.query.filter_by(risque_id=id).first()
    if kri:
        MesureKRI.query.filter_by(kri_id=kri.id).delete()
        db.session.delete(kri)
    
    db.session.delete(risque)
    db.session.commit()
    flash('Risque supprimé avec succès', 'success')
    return redirect(url_for('detail_cartographie', id=cartographie_id))


@app.route('/api/processus/<int:processus_id>/organisation', methods=['GET', 'POST'])
@login_required
def api_organisation_processus(processus_id):
    """API pour gérer les éléments d'organisation (lignes, titres) - CORRIGÉ"""
    if request.method == 'GET':
        try:
            # Pour l'instant, retourner des données vides
            # Vous pouvez implémenter la logique pour récupérer les lignes et titres
            return jsonify({
                'lignes': [],
                'titres': [],
                'zones_risque': []
            })
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    elif request.method == 'POST':
        try:
            data = request.get_json()
            
            # Sauvegarder les éléments d'organisation
            # À implémenter selon votre modèle de données
            
            return jsonify({'success': True, 'message': 'Organisation sauvegardée'})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

# ============================================================================
# FONCTIONS DE SYNCHRONISATION - CORRIGÉES
# ============================================================================

def synchroniser_etape_organigramme(etape_id, action_type, user_id):
    """Synchronise une étape avec l'organigramme fluide - CORRIGÉE"""
    try:
        etape = EtapeProcessus.query.get(etape_id)
        if not etape:
            print(f"❌ Étape {etape_id} non trouvée pour synchronisation")
            return False
        
        print(f"🔄 Synchronisation étape {etape_id} ({action_type})")
        
        # Forcer la synchronisation du processus parent
        synchroniser_organigramme_complet(etape.processus_id)
        
        return True
        
    except Exception as e:
        print(f"❌ Erreur synchronisation étape {etape_id}: {str(e)}")
        return False


@app.route('/admin/synchroniser-donnees')
@login_required
def synchroniser_donnees():
    """Route admin pour forcer la synchronisation des données"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    try:
        from utils import synchroniser_donnees_globales
        resultat = synchroniser_donnees_globales()
        
        if resultat:
            flash('Synchronisation des données réussie', 'success')
        else:
            flash('Erreur lors de la synchronisation', 'error')
            
    except Exception as e:
        flash(f'Erreur synchronisation: {str(e)}', 'error')
    
    return redirect(url_for('dashboard'))

@app.route('/debug/synchronisation')
@login_required
def debug_synchronisation():
    """Route pour debuguer la synchronisation des données"""
    if current_user.role != 'admin':
        flash('Accès réservé aux administrateurs', 'error')
        return redirect(url_for('dashboard'))
    
    from utils import debug_synchronisation as debug_sync
    resultat = debug_sync()
    
    # Afficher les résultats dans la page
    return f"""
    <h1>Debug Synchronisation</h1>
    <pre>
    Total risques: {resultat['total_risques']}
    Risques actifs: {resultat['risques_actifs']} 
    Risques archivés: {resultat['risques_archives']}
    </pre>
    <a href="{{ url_for('dashboard') }}">Retour au dashboard</a>
    """


@app.route('/cartographie')
@login_required
def liste_cartographies():
    """Liste des cartographies avec calcul CORRIGÉ des risques actifs"""
    from sqlalchemy.orm import joinedload
    
    # Récupérer toutes les cartographies avec leurs risques
    cartographies = Cartographie.query\
        .options(joinedload(Cartographie.direction))\
        .options(joinedload(Cartographie.service))\
        .options(joinedload(Cartographie.risques))\
        .all()
    
    print(f"🔍 LISTE CARTOS - {len(cartographies)} cartographies trouvées")
    
    # Précalcul CORRIGÉ des risques actifs
    for cartographie in cartographies:
        # DEBUG: Afficher tous les risques de cette cartographie
        print(f"🔍 Cartographie '{cartographie.nom}': {len(cartographie.risques)} risques totaux")
        
        # FILTRE CORRECT : uniquement les risques non archivés
        # AVEC VÉRIFICATION EXPLICITE de l'attribut is_archived
        risques_actifs = []
        for risque in cartographie.risques:
            # Vérification robuste de l'archivage
            est_archive = getattr(risque, 'is_archived', False)
            if not est_archive:
                risques_actifs.append(risque)
                print(f"   ✅ Risque ACTIF: {risque.reference}")
            else:
                print(f"   ❌ Risque ARCHIVÉ: {risque.reference}")
        
        cartographie.risques_actifs = risques_actifs
        cartographie.nb_risques_actifs = len(risques_actifs)
        
        # DEBUG final pour chaque cartographie
        print(f"📊 Cartographie '{cartographie.nom}': {cartographie.nb_risques_actifs} risques actifs sur {len(cartographie.risques)} totaux")
        
        # Calcul CORRECT des niveaux de risque AVEC DERNIÈRE ÉVALUATION
        niveaux = {'Critique': 0, 'Élevé': 0, 'Moyen': 0, 'Faible': 0}
        
        for risque in cartographie.risques_actifs:
            if risque.evaluations:
                # Prendre la DERNIÈRE évaluation seulement (par date)
                evaluations_triees = sorted(risque.evaluations, key=lambda x: x.created_at, reverse=True)
                derniere_eval = evaluations_triees[0] if evaluations_triees else None
                
                if derniere_eval and derniere_eval.niveau_risque in niveaux:
                    niveaux[derniere_eval.niveau_risque] += 1
                    print(f"   📈 Risque {risque.reference}: {derniere_eval.niveau_risque} (score: {derniere_eval.score_risque})")
        
        cartographie.niveaux_risques = niveaux
        
        # DEBUG des niveaux calculés
        print(f"   🎯 Niveaux calculés: {niveaux}")
    
    # Calcul du total des risques actifs pour les statistiques
    total_risques_actifs_global = sum(cartographie.nb_risques_actifs for cartographie in cartographies)
    print(f"🌍 TOTAL GLOBAL risques actifs: {total_risques_actifs_global}")
    
    return render_template('cartographie/liste.html', cartographies=cartographies)


@app.route('/risque/choisir-cartographie')
@login_required
def choisir_cartographie_risque():
    """Page pour choisir une cartographie avant de créer un risque"""
    cartographies = Cartographie.query.all()
    
    if not cartographies:
        flash('Aucune cartographie disponible. Veuillez d\'abord créer une cartographie.', 'warning')
        return redirect(url_for('nouvelle_cartographie'))
    
    if len(cartographies) == 1:
        # Si une seule cartographie, rediriger directement
        return redirect(url_for('nouveau_risque', cartographie_id=cartographies[0].id))
    
    return render_template('cartographie/choisir_cartographie.html', cartographies=cartographies)

@app.route('/risque/nouveau-sans-cartographie', methods=['GET', 'POST'])
@login_required
def nouveau_risque_sans_cartographie():
    """Créer un risque sans cartographie spécifique (utilise la première disponible)"""
    cartographies = Cartographie.query.all()
    
    if not cartographies:
        flash('Aucune cartographie disponible. Veuillez d\'abord créer une cartographie.', 'error')
        return redirect(url_for('nouvelle_cartographie'))
    
    # Utiliser la première cartographie disponible
    cartographie_id = cartographies[0].id
    
    return redirect(url_for('nouveau_risque', cartographie_id=cartographie_id))
@app.route('/admin/nettoyer-archives', methods=['POST'])
@login_required
def nettoyer_archives():
    """Nettoyer toutes les archives (admin seulement)"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('risques_archives'))
    
    try:
        # Compter avant suppression pour l'affichage
        nb_risques = Risque.query.filter_by(is_archived=True).count()
        
        # Récupérer tous les risques archivés
        risques_archives = Risque.query.filter_by(is_archived=True).all()
        
        for risque in risques_archives:
            # Supprimer les évaluations
            EvaluationRisque.query.filter_by(risque_id=risque.id).delete()
            
            # Supprimer les KRI
            kri = KRI.query.filter_by(risque_id=risque.id).first()
            if kri:
                MesureKRI.query.filter_by(kri_id=kri.id).delete()
                db.session.delete(kri)
            
            # Supprimer le risque
            db.session.delete(risque)
        
        db.session.commit()
        flash(f'{nb_risques} risques archivés ont été supprimés définitivement', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors du nettoyage : {str(e)}', 'error')
    
    return redirect(url_for('risques_archives'))

@app.route('/cartographie/nouvelle', methods=['GET', 'POST'])
@login_required
def nouvelle_cartographie():
    form = CartographieForm()
    
    # Utiliser des valeurs numériques pour les choix
    directions = [(d.id, d.nom) for d in Direction.query.all()]
    form.direction_id.choices = [(0, 'Sélectionnez une direction')] + directions
    form.service_id.choices = [(0, 'Sélectionnez un service')]
    
    if form.validate_on_submit():
        type_cartographie = request.form.get('type_cartographie', 'direction')
        
        # Gérer les valeurs 0 comme None
        direction_id = form.direction_id.data if form.direction_id.data and form.direction_id.data != 0 else None
        service_id = form.service_id.data if type_cartographie == 'service' and form.service_id.data and form.service_id.data != 0 else None
        
        # Validation supplémentaire
        if not direction_id:
            flash('Veuillez sélectionner une direction', 'error')
            return render_template('cartographie/form.html', form=form)
            
        if type_cartographie == 'service' and not service_id:
            flash('Veuillez sélectionner un service pour une cartographie par service', 'error')
            return render_template('cartographie/form.html', form=form)
        
        cartographie = Cartographie(
            nom=form.nom.data,
            description=form.description.data,
            direction_id=direction_id,
            service_id=service_id,
            created_by=current_user.id
        )
        db.session.add(cartographie)
        db.session.commit()
        flash('Cartographie créée avec succès', 'success')
        return redirect(url_for('liste_cartographies'))
    
    return render_template('cartographie/form.html', form=form)

# Route pour créer un KRI sans risque pré-sélectionné
@app.route('/kri/nouveau', methods=['GET'])
@login_required
def nouveau_kri_sans_risque():
    """Page pour choisir un risque avant de créer un KRI"""
    # Rediriger vers une page de choix ou lister les risques disponibles
    risques = Risque.query.filter_by(is_archived=False).all()
    return render_template('kri/form.html', risques=risques)

@app.route('/api/services/<int:direction_id>')
@login_required
def api_services_par_direction(direction_id):
    services = Service.query.filter_by(direction_id=direction_id).all()
    return jsonify([{'id': s.id, 'nom': s.nom} for s in services])

@app.route('/cartographie/<int:id>')
@login_required
def detail_cartographie(id):
    cartographie = Cartographie.query.get_or_404(id)
    
    # ========== GESTION DES CAMPAGNES ==========
    # Récupérer ou créer une campagne active
    campagne_active = CampagneEvaluation.query.filter_by(
        cartographie_id=id,
        statut='en_cours'
    ).first()
    
    if not campagne_active:
        # Créer une campagne par défaut avec l'année en cours
        annee_courante = datetime.now().year
        campagne_active = CampagneEvaluation(
            cartographie_id=id,
            nom=f"Campagne {annee_courante}",
            description=f"Évaluation annuelle {annee_courante}",
            date_debut=datetime.now().date(),
            statut='en_cours',
            created_by=current_user.id
        )
        db.session.add(campagne_active)
        db.session.commit()
        print(f"✅ Campagne par défaut créée: {campagne_active.nom}")
    
    # Récupérer toutes les campagnes pour le sélecteur
    campagnes = CampagneEvaluation.query.filter_by(
        cartographie_id=id
    ).order_by(CampagneEvaluation.created_at.desc()).all()
    
    # ========== RÉCUPÉRATION DES ÉVALUATIONS DE LA CAMPAGNE ACTIVE ==========
    evaluations_campagne = []
    risques_avec_evaluation = []
    
    for risque in cartographie.risques:
        # Ignorer les risques archivés
        if hasattr(risque, 'is_archived') and risque.is_archived:
            continue
        
        # Chercher l'évaluation pour ce risque dans la campagne active
        evaluation = EvaluationRisque.query.filter_by(
            risque_id=risque.id,
            campagne_id=campagne_active.id
        ).order_by(EvaluationRisque.created_at.desc()).first()
        
        if evaluation:
            # Vérifier que l'évaluation a des valeurs valides
            impact = (evaluation.impact_conf or 
                     evaluation.impact_val or 
                     evaluation.impact_pre)
            probabilite = (evaluation.probabilite_conf or 
                          evaluation.probabilite_val or 
                          evaluation.probabilite_pre)
            
            if impact and probabilite and impact > 0 and probabilite > 0:
                print(f"📊 Évaluation valide pour {risque.reference} dans campagne {campagne_active.nom}")
                evaluations_campagne.append(evaluation)
            
            risques_avec_evaluation.append({
                'risque': risque,
                'evaluation': evaluation,
                'est_evalue': True
            })
        else:
            # Pas d'évaluation dans cette campagne
            risques_avec_evaluation.append({
                'risque': risque,
                'evaluation': None,
                'est_evalue': False
            })
    
    print(f"📊 Cartographie {cartographie.nom}: {len(evaluations_campagne)} évaluations valides dans la campagne '{campagne_active.nom}'")
    
    # ========== GÉNÉRATION DES MATRICES ==========
    if evaluations_campagne:
        try:
            from utils import generer_matrice_risques, generer_matrice_risque_specifique
            
            print(f"🔄 Génération matrice classique pour campagne {campagne_active.nom}...")
            matrice_classique = generer_matrice_risques(evaluations_campagne, 'classique')
            
            print(f"🔄 Génération matrice criticité pour campagne {campagne_active.nom}...")
            matrice_criticite = generer_matrice_risques(evaluations_campagne, 'criticite')
            
            print(f"🔄 Génération matrice priorisation pour campagne {campagne_active.nom}...")
            matrice_priorisation = generer_matrice_risques(evaluations_campagne, 'priorisation')
            
            # Générer une matrice par défaut avec le premier risque en surbrillance
            risque_surbrillance = None
            risques_actifs = [r for r in cartographie.risques if not getattr(r, 'is_archived', False)]
            if risques_actifs:
                risque_surbrillance = risques_actifs[0]
                # Chercher son évaluation dans la campagne active
                evaluation_surbrillance = None
                for eval_item in evaluations_campagne:
                    if eval_item.risque_id == risque_surbrillance.id:
                        evaluation_surbrillance = eval_item
                        break
                
                if evaluation_surbrillance:
                    print(f"🎯 Génération matrice surbrillance pour: {risque_surbrillance.reference}")
                    matrice_surbrillance = generer_matrice_risque_specifique(evaluations_campagne, risque_surbrillance)
                else:
                    matrice_surbrillance = None
            else:
                matrice_surbrillance = None
                
        except Exception as e:
            print(f"❌ Erreur génération matrices: {e}")
            import traceback
            traceback.print_exc()
            # Matrices vides en cas d'erreur
            matrice_classique = None
            matrice_criticite = None
            matrice_priorisation = None
            matrice_surbrillance = None
    else:
        # Pas d'évaluations dans cette campagne, matrices vides
        print(f"⚠️ Aucune évaluation valide trouvée dans la campagne '{campagne_active.nom}'")
        matrice_classique = None
        matrice_criticite = None
        matrice_priorisation = None
        matrice_surbrillance = None
    
    # ========== TABLEAU DE BORDEAUX (basé sur la campagne active) ==========
    tableau_bordeaux = generer_tableau_bordeaux_campagne(cartographie.risques, campagne_active.id)
    
    # ========== STATISTIQUES ==========
    nb_risques_total = len([r for r in cartographie.risques if not getattr(r, 'is_archived', False)])
    nb_risques_evalues = len([r for r in risques_avec_evaluation if r['est_evalue']])
    progression_campagne = int((nb_risques_evalues / nb_risques_total * 100) if nb_risques_total > 0 else 0)
    
    return render_template('cartographie/detail.html',
                         cartographie=cartographie,
                         campagne_active=campagne_active,
                         campagnes=campagnes,
                         risques_avec_evaluation=risques_avec_evaluation,
                         nb_risques_total=nb_risques_total,
                         nb_risques_evalues=nb_risques_evalues,
                         progression_campagne=progression_campagne,
                         matrice_classique=matrice_classique,
                         matrice_criticite=matrice_criticite,
                         matrice_priorisation=matrice_priorisation,
                         matrice_surbrillance=matrice_surbrillance,
                         tableau_bordeaux=tableau_bordeaux)


def generer_tableau_bordeaux_campagne(risques, campagne_id):
    """Génère le tableau de Bordeaux pour une campagne spécifique"""
    tableau = {
        'actions_prioritaires': [],
        'surveillance_renforcee': [],
        'surveillance_courante': [],
        'actions_limitees': []
    }
    
    for risque in risques:
        if hasattr(risque, 'is_archived') and risque.is_archived:
            continue
            
        # Chercher l'évaluation dans la campagne spécifique
        evaluation = EvaluationRisque.query.filter_by(
            risque_id=risque.id,
            campagne_id=campagne_id
        ).first()
        
        if evaluation:
            # Calculer les valeurs finales
            impact_final = (evaluation.impact_conf or 
                           evaluation.impact_val or 
                           evaluation.impact_pre)
            probabilite_final = (evaluation.probabilite_conf or 
                                evaluation.probabilite_val or 
                                evaluation.probabilite_pre)
            
            if impact_final and probabilite_final:
                score = impact_final * probabilite_final
                
                item = {
                    'risque': risque,
                    'evaluation': evaluation,
                    'score': score,
                    'impact': impact_final,
                    'probabilite': probabilite_final
                }
                
                if score >= 17:  # Critique
                    tableau['actions_prioritaires'].append(item)
                elif score >= 11:  # Élevé
                    tableau['surveillance_renforcee'].append(item)
                elif score >= 5:  # Moyen
                    tableau['surveillance_courante'].append(item)
                else:  # Faible
                    tableau['actions_limitees'].append(item)
    
    return tableau

@app.route('/cartographie/<int:cartographie_id>/evaluer-tous/<int:campagne_id>')
@login_required
def evaluer_tous_risques(cartographie_id, campagne_id):
    """Page pour évaluer tous les risques d'une campagne"""
    cartographie = Cartographie.query.get_or_404(cartographie_id)
    campagne = CampagneEvaluation.query.get_or_404(campagne_id)
    
    # Vérifier que la campagne appartient à la cartographie
    if campagne.cartographie_id != cartographie_id:
        flash('Cette campagne ne correspond pas à cette cartographie', 'error')
        return redirect(url_for('detail_cartographie', id=cartographie_id))
    
    # Récupérer tous les risques non archivés
    risques = [r for r in cartographie.risques if not getattr(r, 'is_archived', False)]
    
    # Pour chaque risque, vérifier s'il a une évaluation dans cette campagne
    risques_avec_evaluation = []
    for risque in risques:
        evaluation = EvaluationRisque.query.filter_by(
            risque_id=risque.id,
            campagne_id=campagne_id
        ).first()
        
        risques_avec_evaluation.append({
            'risque': risque,
            'evaluation': evaluation,
            'est_evalue': evaluation is not None
        })
    
    return render_template('cartographie/evaluer_tous.html',
                         cartographie=cartographie,
                         campagne=campagne,
                         risques_avec_evaluation=risques_avec_evaluation)


# Route création risque
@app.route('/risque/nouveau/<int:cartographie_id>', methods=['GET', 'POST'])
@login_required
def nouveau_risque(cartographie_id):
    """Créer un nouveau risque"""
    cartographie = Cartographie.query.get_or_404(cartographie_id)
    
    # Vérifier les permissions
    if not current_user.has_permission('can_manage_risks'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    form = RisqueForm()
    
    # Récupérer les configurations de listes déroulantes
    categories_liste = ConfigurationListeDeroulante.query.filter_by(
        nom_technique='categorie'
    ).first()
    
    types_risque_liste = ConfigurationListeDeroulante.query.filter_by(
        nom_technique='type_risque'
    ).first()
    
    # Récupérer les champs configurés
    champs_configures = ConfigurationChampRisque.query.filter_by(
        est_actif=True
    ).order_by('section', 'ordre_affichage').all()
    
    # Configuration fichiers
    config_fichiers = {
        'extensions': list(app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'png', 'txt'})),
        'taille_max_mo': app.config.get('MAX_CONTENT_LENGTH', 10 * 1024 * 1024) // (1024 * 1024),
        'categories': ['document', 'image', 'analyse', 'autre']
    }
    
    if form.validate_on_submit():
        # Générer une référence automatique
        dernier_risque = Risque.query.order_by(Risque.id.desc()).first()
        nouvelle_ref = f"RISQ-{(dernier_risque.id + 1) if dernier_risque else 1:04d}"
        
        # Créer le risque
        risque = Risque(
            reference=nouvelle_ref,
            intitule=form.intitule.data,
            description=form.description.data,
            processus_concerne=form.processus_concerne.data,
            categorie=request.form.get('categorie', form.categorie.data) if categories_liste else form.categorie.data,
            type_risque=request.form.get('type_risque', form.type_risque.data) if types_risque_liste else form.type_risque.data,
            cause_racine=form.cause_racine.data,
            consequences=form.consequences.data,
            cartographie_id=cartographie_id,
            created_by=current_user.id
        )
        db.session.add(risque)
        db.session.flush()  # Pour obtenir l'ID du risque
        
        # Gérer les champs personnalisés
        for champ in champs_configures:
            field_name = f'champ_{champ.nom_technique}'
            fichier_name = f'fichier_{champ.nom_technique}'
            
            if champ.type_champ == 'fichier':
                # Gestion des fichiers
                if fichier_name in request.files:
                    fichier = request.files[fichier_name]
                    if fichier and fichier.filename:
                        nom_fichier = secure_filename(fichier.filename)
                        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                        nom_unique = f"{timestamp}_{nom_fichier}"
                        
                        dossier = os.path.join(app.config['UPLOAD_FOLDER'], 'risques', str(risque.id))
                        os.makedirs(dossier, exist_ok=True)
                        chemin = os.path.join(dossier, nom_unique)
                        
                        fichier.save(chemin)
                        
                        champ_perso = ChampPersonnaliseRisque(
                            risque_id=risque.id,
                            nom_technique=champ.nom_technique
                        )
                        champ_perso.set_valeur(nom_fichier)
                        db.session.add(champ_perso)
            else:
                # Gestion des autres types de champs
                if field_name in request.form:
                    valeur = request.form[field_name]
                    
                    if champ.type_champ == 'checkbox':
                        valeur = valeur == 'true'
                    elif champ.type_champ == 'multiselect':
                        valeurs = request.form.getlist(field_name)
                        valeur = valeurs
                    
                    # Ne créer le champ que si valeur non vide ou champ obligatoire
                    if valeur or (champ.est_obligatoire and valeur != ''):
                        champ_perso = ChampPersonnaliseRisque(
                            risque_id=risque.id,
                            nom_technique=champ.nom_technique
                        )
                        champ_perso.set_valeur(valeur)
                        db.session.add(champ_perso)
        
        # Gérer les fichiers additionnels
        for i in range(10):
            fichier_key = f'fichier_additionnel_{i}'
            categorie_key = f'categorie_fichier_{i}'
            description_key = f'description_fichier_{i}'
            
            if fichier_key in request.files:
                fichier = request.files[fichier_key]
                if fichier and fichier.filename:
                    nom_fichier = secure_filename(fichier.filename)
                    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                    nom_unique = f"{timestamp}_{nom_fichier}"
                    
                    dossier = os.path.join(app.config['UPLOAD_FOLDER'], 'risques', str(risque.id))
                    os.makedirs(dossier, exist_ok=True)
                    chemin = os.path.join(dossier, nom_unique)
                    
                    fichier.save(chemin)
                    
                    fichier_db = FichierRisque(
                        risque_id=risque.id,
                        nom_fichier=nom_fichier,
                        chemin_fichier=chemin,
                        type_fichier=fichier.content_type,
                        taille=os.path.getsize(chemin),
                        categorie=request.form.get(categorie_key, 'document'),
                        description=request.form.get(description_key, ''),
                        uploaded_by=current_user.id
                    )
                    db.session.add(fichier_db)
        
        db.session.commit()
        
        # 🔥 DÉCLENCHEMENT AUTOMATIQUE DES MISES À JOUR
        declencher_mise_a_jour_risque(risque.id, 'creation', current_user.id)
        
        flash('Risque créé avec succès', 'success')
        return redirect(url_for('detail_cartographie', id=cartographie_id))
    
    return render_template('cartographie/risque_form.html',
                         form=form,
                         cartographie=cartographie,
                         action='creer',
                         categories_liste=categories_liste,
                         types_risque_liste=types_risque_liste,
                         champs_configures=champs_configures,
                         valeurs_existantes={},
                         config_fichiers=config_fichiers)

@app.route('/cartographie/<int:cartographie_id>/risque/<int:risque_id>/matrice')
@login_required
def matrice_risque_specifique(cartographie_id, risque_id):
    cartographie = Cartographie.query.get_or_404(cartographie_id)
    risque_cible = Risque.query.get_or_404(risque_id)
    
    # Vérifier que le risque appartient à la cartographie
    if risque_cible.cartographie_id != cartographie_id:
        flash('Ce risque ne fait pas partie de cette cartographie', 'error')
        return redirect(url_for('detail_cartographie', id=cartographie_id))
    
    # Récupérer TOUTES les évaluations VALIDES des risques non archivés
    evaluations = []
    for risque in cartographie.risques:
        # Ignorer les risques archivés
        if hasattr(risque, 'is_archived') and risque.is_archived:
            continue
            
        # Prendre TOUTES les évaluations pour avoir une vue complète
        for evaluation in risque.evaluations:
            # Vérifier que l'évaluation a des valeurs valides selon la priorité
            impact = (evaluation.impact_conf or 
                     evaluation.impact_val or 
                     evaluation.impact_pre)
            probabilite = (evaluation.probabilite_conf or 
                          evaluation.probabilite_val or 
                          evaluation.probabilite_pre)
            
            if impact and probabilite and impact > 0 and probabilite > 0:
                evaluations.append(evaluation)
    
    print(f"🎯 Matrice spécifique - Cartographie: {cartographie.nom}")
    print(f"🎯 Risque cible: {risque_cible.reference}")
    print(f"📊 Total évaluations valides: {len(evaluations)}")
    
    # Générer la matrice avec le risque en surbrillance
    try:
        matrice_surbrillance = generer_matrice_risque_specifique(evaluations, risque_cible)
    except Exception as e:
        print(f"❌ Erreur génération matrice spécifique: {e}")
        flash('Erreur lors de la génération de la matrice', 'error')
        return redirect(url_for('detail_cartographie', id=cartographie_id))
    
    return render_template('cartographie/matrice_risque.html',
                         cartographie=cartographie,
                         risque_cible=risque_cible,
                         matrice_surbrillance=matrice_surbrillance)

from PIL import Image as PILImage, ImageDraw, ImageFont
import io

@app.route('/logigramme/<int:activite_id>/export-visuel')
@login_required
def export_logigramme_visuel(activite_id):
    """Export PDF avec diagramme visuel utilisant Pillow"""
    try:
        activite = ProcessusActivite.query.filter_by(
            id=activite_id, 
            created_by=current_user.id
        ).first_or_404()
        
        elements = ElementLogigramme.query.filter_by(activite_id=activite_id).all()
        liens = LienLogigramme.query.filter_by(activite_id=activite_id).all()
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4))
        story = []
        
        styles = getSampleStyleSheet()
        
        # Titre
        story.append(Paragraph(f"<b>LOGIGRAMME VISUEL - {activite.nom}</b>", 
                             ParagraphStyle('Title', parent=styles['Heading1'], fontSize=16, alignment=1)))
        
        if activite.description:
            story.append(Paragraph(f"<i>{activite.description}</i>", 
                                 ParagraphStyle('Desc', alignment=1, textColor=colors.grey)))
        
        story.append(Spacer(1, 20))
        
        # === CRÉER UN DIAGRAMME AVEC PILLOW ===
        
        # Créer une image avec Pillow
        img_width, img_height = 800, 400
        img = PILImage.new('RGB', (img_width, img_height), color='white')
        draw = ImageDraw.Draw(img)
        
        try:
            # Charger une police (utiliser une police par défaut si échoue)
            try:
                font = ImageFont.truetype("arial.ttf", 12)
            except:
                font = ImageFont.load_default()
            
            # Organiser les éléments en grille
            num_elements = len(elements)
            cols = min(3, num_elements)
            rows = (num_elements + cols - 1) // cols
            
            cell_width = img_width // cols
            cell_height = img_height // rows
            
            element_positions = {}
            
            # Dessiner les éléments
            for i, element in enumerate(elements):
                col = i % cols
                row = i // cols
                
                x = col * cell_width + cell_width // 2
                y = row * cell_height + cell_height // 2
                
                element_positions[element.id] = (x, y)
                
                # Couleur selon le type
                colors_map = {
                    'debut': '#10b981',
                    'fin': '#6b7280',
                    'action': '#3b82f6',
                    'controle': '#f59e0b',
                    'risque': '#ef4444',
                    'organisation': '#8b5cf6',
                    'titre': '#1e293b'
                }
                
                color = colors_map.get(element.type_element, '#94a3b8')
                
                # Dessiner un rectangle
                rect_size = 80
                draw.rectangle([x - rect_size//2, y - rect_size//4, 
                              x + rect_size//2, y + rect_size//4],
                             fill=color, outline='black', width=2)
                
                # Ajouter le texte
                text = element.libelle[:15] + '...' if len(element.libelle) > 15 else element.libelle
                text_bbox = draw.textbbox((0, 0), text, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                text_height = text_bbox[3] - text_bbox[1]
                
                draw.text((x - text_width//2, y - text_height//2),
                         text, fill='white', font=font)
                
                # Type en petit
                type_text = element.type_element.upper()
                type_bbox = draw.textbbox((0, 0), type_text, font=ImageFont.load_default())
                type_width = type_bbox[2] - type_bbox[0]
                
                draw.text((x - type_width//2, y - rect_size//4 - 15),
                         type_text, fill='black', font=ImageFont.load_default())
            
            # Dessiner les liens
            for lien in liens:
                if lien.element_source_id in element_positions and lien.element_cible_id in element_positions:
                    x1, y1 = element_positions[lien.element_source_id]
                    x2, y2 = element_positions[lien.element_cible_id]
                    
                    # Type de lien
                    lien_type = lien.style.get('type', 'normal') if lien.style else 'normal'
                    if lien_type == 'oui':
                        line_color = '#10b981'
                    elif lien_type == 'non':
                        line_color = '#ef4444'
                    else:
                        line_color = '#475569'
                    
                    # Dessiner la ligne
                    draw.line([x1, y1 + 20, x2, y2 - 20],
                             fill=line_color, width=3)
                    
                    # Flèche
                    draw.polygon([x2, y2 - 20,
                                x2 - 10, y2 - 30,
                                x2 + 10, y2 - 30],
                               fill=line_color, outline=line_color)
            
            # Ajouter un titre à l'image
            title = f"Diagramme de {activite.nom}"
            title_bbox = draw.textbbox((0, 0), title, font=font)
            title_width = title_bbox[2] - title_bbox[0]
            draw.text((img_width//2 - title_width//2, 20),
                     title, fill='black', font=font)
            
        except Exception as e:
            print(f"Erreur création image: {e}")
            # Dessiner un message d'erreur simple
            draw.rectangle([0, 0, img_width, img_height], fill='white')
            draw.text((img_width//2 - 100, img_height//2),
                     "Diagramme non disponible", fill='red')
        
        # Sauvegarder l'image dans un buffer
        img_buffer = BytesIO()
        img.save(img_buffer, format='PNG')
        img_buffer.seek(0)
        
        # Ajouter l'image au PDF
        story.append(Paragraph("<b>Représentation graphique:</b>", styles['Heading2']))
        story.append(Spacer(1, 10))
        
        pdf_img = Image(img_buffer, width=400, height=200)
        pdf_img.hAlign = 'CENTER'
        story.append(pdf_img)
        
        story.append(Spacer(1, 20))
        
        # === LÉGENDE ===
        story.append(Paragraph("<b>Légende:</b>", styles['Heading2']))
        
        legende_data = [
            ['Début', 'Point de départ', '🟢'],
            ['Action', 'Activité à réaliser', '🔵'],
            ['Contrôle', 'Point de décision', '🟡'],
            ['Risque', 'Risque identifié', '🔴'],
            ['Fin', 'Point de fin', '⚫'],
            ['Lien OUI', 'Connexion positive', '━━━▶'],
            ['Lien NON', 'Connexion négative', '⸺⸺▶']
        ]
        
        legende_table = Table(legende_data, colWidths=[3*cm, 6*cm, 2*cm])
        legende_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
            ('PADDING', (0, 0), (-1, -1), 5)
        ]))
        
        story.append(legende_table)
        
        # === INFORMATIONS ===
        story.append(Spacer(1, 20))
        
        info_data = [
            ['Nom du processus:', activite.nom],
            ['Éléments:', str(len(elements))],
            ['Connexions:', str(len(liens))],
            ['Date d\'export:', datetime.now().strftime('%d/%m/%Y %H:%M:%S')]
        ]
        
        info_table = Table(info_data, colWidths=[4*cm, 5*cm])
        info_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('PADDING', (0, 0), (-1, -1), 6)
        ]))
        
        story.append(info_table)
        
        # Générer le PDF
        doc.build(story)
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"logigramme_visuel_{activite.nom}.pdf",
            mimetype='application/pdf'
        )
        
    except Exception as e:
        print(f"❌ Erreur export visuel: {str(e)}")
        import traceback
        traceback.print_exc()
        return f"Erreur: {str(e)}", 500

@app.route('/logigramme/<int:activite_id>/export-json')
@login_required
def export_logigramme_json(activite_id):
    """Exporter les données du logigramme en JSON"""
    activite = ProcessusActivite.query.filter_by(
        id=activite_id, 
        created_by=current_user.id
    ).first_or_404()
    
    elements = ElementLogigramme.query.filter_by(activite_id=activite_id).all()
    liens = LienLogigramme.query.filter_by(activite_id=activite_id).all()
    
    data = {
        'logigramme': {
            'id': activite.id,
            'nom': activite.nom,
            'description': activite.description,
            'created_at': activite.created_at.isoformat() if activite.created_at else None,
            'updated_at': activite.updated_at.isoformat() if activite.updated_at else None
        },
        'elements': [
            {
                'id': e.id,
                'type': e.type_element,
                'libelle': e.libelle,
                'description': e.description,
                'position_x': e.position_x,
                'position_y': e.position_y,
                'style': e.style or {}
            } for e in elements
        ],
        'liens': [
            {
                'id': l.id,
                'source_id': l.element_source_id,
                'cible_id': l.element_cible_id,
                'libelle': l.libelle,
                'style': l.style or {}
            } for l in liens
        ],
        'metadata': {
            'export_date': datetime.now().isoformat(),
            'total_elements': len(elements),
            'total_liens': len(liens),
            'export_format': 'json',
            'version': '1.0'
        }
    }
    
    buffer = BytesIO()
    import json
    buffer.write(json.dumps(data, indent=2, ensure_ascii=False).encode('utf-8'))
    buffer.seek(0)
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"logigramme_{activite.nom}.json",
        mimetype='application/json'
    )


@app.route('/risque/<int:risque_id>/evaluer-campagne/<int:campagne_id>', methods=['GET', 'POST'])
@login_required
def evaluer_risque_campagne(risque_id, campagne_id):
    """Évaluer un risque dans une campagne spécifique"""
    risque = Risque.query.get_or_404(risque_id)
    campagne = CampagneEvaluation.query.get_or_404(campagne_id)
    
    # Vérifier la cohérence
    if risque.cartographie_id != campagne.cartographie_id:
        flash('Le risque et la campagne ne correspondent pas à la même cartographie', 'error')
        return redirect(url_for('detail_cartographie', id=risque.cartographie_id))
    
    # S'assurer que cette campagne est active
    # Désactiver les autres campagnes actives de cette cartographie
    CampagneEvaluation.query.filter_by(
        cartographie_id=risque.cartographie_id,
        statut='en_cours'
    ).update({'statut': 'terminee'})
    
    # Activer cette campagne
    campagne.statut = 'en_cours'
    db.session.commit()
    
    # Rediriger vers l'évaluation triphasée
    flash(f'Campagne "{campagne.nom}" activée', 'success')
    return redirect(url_for('evaluer_risque_triphase', id=risque_id))

# Route évaluation risque
@app.route('/risque/<int:id>/evaluation', methods=['GET', 'POST'])
@login_required
def evaluer_risque(id):
    risque = Risque.query.get_or_404(id)
    form = EvaluationForm()
    
    if form.validate_on_submit():
        score_risque = form.impact.data * form.probabilite.data
        niveau_risque, couleur = calculer_niveau_risque(form.impact.data, form.probabilite.data)
        
        evaluation = EvaluationRisque(
            risque_id=id,
            type_evaluation='pre_evaluation',
            evaluateur_id=current_user.id,
            impact=form.impact.data,
            probabilite=form.probabilite.data,
            niveau_maitrise=form.niveau_maitrise.data,
            commentaire=form.commentaire.data,
            score_risque=score_risque,
            niveau_risque=niveau_risque
        )
        
        db.session.add(evaluation)
        db.session.commit()
        
        # 🔥 DÉCLENCHEMENT AUTOMATIQUE DES MISES À JOUR
        donnees_evaluation = {
            'niveau_risque': niveau_risque,
            'score_risque': score_risque,
            'impact': form.impact.data,
            'probabilite': form.probabilite.data
        }
        declencher_mise_a_jour_risque(id, 'evaluation', current_user.id, donnees_evaluation)
        
        # 🔥 SYNCHRONISATION SPÉCIFIQUE DES MATRICES
        synchroniser_matrices_apres_evaluation(risque.cartographie_id)
        
        flash('Évaluation enregistrée avec succès', 'success')
        return redirect(url_for('detail_cartographie', id=risque.cartographie_id))
    
    return render_template('cartographie/evaluation.html', form=form, risque=risque)

def synchroniser_matrices_apres_evaluation(cartographie_id):
    """Synchronise toutes les matrices après une évaluation"""
    from models import Cartographie
    
    cartographie = Cartographie.query.get(cartographie_id)
    if not cartographie:
        return
    
    print(f"🔄 Synchronisation des matrices pour {cartographie.nom}")
    
    # Marquer la cartographie comme nécessitant une regénération des matrices
    cartographie.derniere_sync_matrices = datetime.utcnow()
    
    try:
        db.session.commit()
        print(f"✅ Matrices marquées pour regénération pour {cartographie.nom}")
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur synchronisation matrices: {str(e)}")

def invalider_cache_matrices(cartographie_id):
    """Invalide le cache des matrices"""
    cache_keys = [
        f'matrice_classique_{cartographie_id}',
        f'matrice_criticite_{cartographie_id}', 
        f'matrice_priorisation_{cartographie_id}',
        f'matrice_surbrillance_{cartographie_id}'
    ]
    
    for key in cache_keys:
        # Implémentation de l'invalidation du cache
        print(f"🗑️ Cache matrice invalidé: {key}")


@app.route('/kri', methods=['GET', 'POST'])
@login_required
def liste_kri():
    """Liste des indicateurs (KRI et KPI)"""
    
    if request.method == 'POST':
        return creer_kri_depuis_liste()
    
    # Récupérer les filtres
    filter_type = request.args.get('filter', '')
    
    # Récupérer tous les indicateurs actifs
    query = KRI.query.filter_by(est_actif=True)
    
    # Appliquer les filtres
    if filter_type == 'alertes':
        # Sous-requête pour la dernière mesure
        derniere_mesure_subq = db.session.query(
            MesureKRI.kri_id,
            func.max(MesureKRI.date_mesure).label('max_date')
        ).group_by(MesureKRI.kri_id).subquery()
        
        query = query.join(
            derniere_mesure_subq, KRI.id==derniere_mesure_subq.c.kri_id
        ).join(
            MesureKRI, and_(
                MesureKRI.kri_id==KRI.id,
                MesureKRI.date_mesure==derniere_mesure_subq.c.max_date
            )
        ).filter(
            KRI.seuil_alerte.isnot(None),
            MesureKRI.valeur.isnot(None),
            db.or_(
                db.and_(
                    KRI.sens_evaluation_seuil=='superieur',
                    MesureKRI.valeur >= KRI.seuil_alerte
                ),
                db.and_(
                    KRI.sens_evaluation_seuil=='inferieur',
                    MesureKRI.valeur <= KRI.seuil_alerte
                )
            )
        )
    
    elif filter_type == 'proches_seuils':
        derniere_mesure_subq = db.session.query(
            MesureKRI.kri_id,
            func.max(MesureKRI.date_mesure).label('max_date')
        ).group_by(MesureKRI.kri_id).subquery()
        
        query = query.join(
            derniere_mesure_subq, KRI.id==derniere_mesure_subq.c.kri_id
        ).join(
            MesureKRI, and_(
                MesureKRI.kri_id==KRI.id,
                MesureKRI.date_mesure==derniere_mesure_subq.c.max_date
            )
        ).filter(
            KRI.seuil_alerte.isnot(None),
            MesureKRI.valeur.isnot(None),
            db.or_(
                db.and_(
                    KRI.sens_evaluation_seuil=='superieur',
                    MesureKRI.valeur >= (KRI.seuil_alerte * 0.9),
                    MesureKRI.valeur < KRI.seuil_alerte
                ),
                db.and_(
                    KRI.sens_evaluation_seuil=='inferieur',
                    MesureKRI.valeur <= (KRI.seuil_alerte * 1.1),
                    MesureKRI.valeur > KRI.seuil_alerte
                )
            )
        )
    
    elif filter_type == 'mesures_retard':
        date_limite = datetime.utcnow() - timedelta(days=30)
        derniere_mesure_subq = db.session.query(
            MesureKRI.kri_id,
            func.max(MesureKRI.date_mesure).label('max_date')
        ).group_by(MesureKRI.kri_id).subquery()
        
        query = query.outerjoin(
            derniere_mesure_subq, KRI.id==derniere_mesure_subq.c.kri_id
        ).filter(
            KRI.frequence_mesure.isnot(None),
            db.or_(
                derniere_mesure_subq.c.max_date.is_(None),
                derniere_mesure_subq.c.max_date < date_limite.date()
            )
        )
    
    kris = query.order_by(
        KRI.type_indicateur.desc(),  # KRI d'abord, puis KPI
        KRI.nom
    ).all()
    
    # Calculer les statistiques
    stats = KRI.get_statistiques_globales() if hasattr(KRI, 'get_statistiques_globales') else {
        'total': len(kris),
        'kris': len([k for k in kris if k.type_indicateur == 'kri']),
        'kpis': len([k for k in kris if k.type_indicateur == 'kpi'])
    }
    
    # Récupérer les données pour le formulaire
    utilisateurs = User.query.filter_by(is_active=True).all()
    risques_disponibles = Risque.query.filter_by(is_archived=False).all()
    
    # Calculer la tendance pour chaque indicateur
    for kri in kris:
        kri.tendance = calculer_tendance_kri(kri.mesures) if kri.mesures else 'stable'
    
    return render_template('kri/liste.html', 
                         kris=kris,
                         stats=stats,
                         utilisateurs=utilisateurs,
                         risques_disponibles=risques_disponibles,
                         filter_type=filter_type,  # Passer le filtre au template
                         datetime=datetime)

@app.route('/kri/nouveau', methods=['GET'])
@login_required
def nouveau_kri_form():
    """Afficher le formulaire de création d'un indicateur"""
    
    # Récupérer les données nécessaires
    utilisateurs = User.query.filter_by(is_active=True).all()
    risques_disponibles = Risque.query.filter_by(is_archived=False).all()
    
    return render_template('kri/form.html',
                         action='creer',
                         utilisateurs=utilisateurs,
                         risques_disponibles=risques_disponibles)

@app.route('/kri/nouveau/<int:risque_id>', methods=['GET'])
@login_required
def nouveau_kri(risque_id):
    """Afficher le formulaire pour créer un KRI associé à un risque spécifique"""
    risque = Risque.query.get_or_404(risque_id)
    
    # Vérifier les permissions
    if not current_user.has_permission('can_manage_kri'):
        flash('Vous n\'avez pas les permissions pour créer un indicateur', 'error')
        return redirect(url_for('detail_risque', id=risque_id))
    
    # Vérifier s'il y a déjà un KRI pour ce risque
    kri_existant = KRI.query.filter_by(risque_id=risque_id, type_indicateur='kri', est_actif=True).first()
    if kri_existant:
        flash(f'Un KRI existe déjà pour ce risque: {kri_existant.nom}', 'warning')
        return redirect(url_for('detail_risque', id=risque_id))
    
    # Préparer les données pour le template
    utilisateurs = User.query.filter_by(is_active=True).all()
    risques_disponibles = Risque.query.filter_by(is_archived=False).all()
    
    return render_template('kri/form.html',
                         action='creer',
                         risque_id=risque_id,
                         risque_associe=risque,
                         utilisateurs=utilisateurs,
                         risques_disponibles=risques_disponibles)

# Route pour modifier un KRI (corrigée)
@app.route('/kri/<int:kri_id>/modifier', methods=['GET', 'POST'])
@login_required
def modifier_kri(kri_id):
    """Modifier un indicateur (KRI ou KPI) existant"""
    kri = KRI.query.get_or_404(kri_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            current_user.id == kri.created_by or
            current_user.id == kri.responsable_mesure_id):
        flash('Vous n\'avez pas les permissions pour modifier cet indicateur', 'error')
        return redirect(url_for('liste_kri'))
    
    # Préparer les données pour le template
    utilisateurs = User.query.filter_by(is_active=True).all()
    risques_disponibles = Risque.query.filter_by(is_archived=False).all()
    
    if request.method == 'POST':
        try:
            # Récupérer les données du formulaire
            type_indicateur = request.form.get('type_indicateur', 'kri')
            risque_id = request.form.get('risque_id')
            nom = request.form.get('nom')
            description = request.form.get('description')
            formule_calcul = request.form.get('formule_calcul')
            unite_mesure = request.form.get('unite_mesure')
            frequence_mesure = request.form.get('frequence_mesure')
            seuil_alerte = request.form.get('seuil_alerte')
            seuil_critique = request.form.get('seuil_critique')
            sens_evaluation_seuil = request.form.get('sens_evaluation_seuil', 'superieur')
            responsable_mesure_id = request.form.get('responsable_mesure_id')
            categorie = request.form.get('categorie')
            source_donnees = request.form.get('source_donnees')
            notes_internes = request.form.get('notes_internes')
            
            # Validation
            if not nom:
                flash('Le nom de l\'indicateur est obligatoire', 'error')
                return redirect(url_for('modifier_kri', kri_id=kri_id))
            
            if not frequence_mesure:
                flash('La fréquence de mesure est obligatoire', 'error')
                return redirect(url_for('modifier_kri', kri_id=kri_id))
            
            # Vérifier si le risque est spécifié
            if risque_id:
                risque = Risque.query.get(int(risque_id))
                if not risque:
                    flash('Risque non trouvé', 'error')
                    return redirect(url_for('modifier_kri', kri_id=kri_id))
                
                # Pour les KRI, vérifier s'il y a déjà un autre KRI pour ce risque
                if type_indicateur == 'kri' and int(risque_id) != kri.risque_id:
                    kri_existant = KRI.query.filter(
                        KRI.risque_id == int(risque_id),
                        KRI.type_indicateur == 'kri',
                        KRI.est_actif == True,
                        KRI.id != kri_id
                    ).first()
                    
                    if kri_existant:
                        flash(f'Un KRI existe déjà pour le risque {risque.reference}. Vous pouvez quand même continuer.', 'warning')
            
            # Sauvegarder les anciennes valeurs pour l'historique
            anciennes_valeurs = {
                'type_indicateur': kri.type_indicateur,
                'nom': kri.nom,
                'risque_id': kri.risque_id,
                'seuil_alerte': kri.seuil_alerte,
                'seuil_critique': kri.seuil_critique,
                'sens_evaluation_seuil': kri.sens_evaluation_seuil
            }
            
            # Mettre à jour l'indicateur
            kri.type_indicateur = type_indicateur
            kri.risque_id = int(risque_id) if risque_id else None
            kri.nom = nom
            kri.description = description
            kri.formule_calcul = formule_calcul
            kri.unite_mesure = unite_mesure
            kri.frequence_mesure = frequence_mesure
            kri.seuil_alerte = float(seuil_alerte) if seuil_alerte else None
            kri.seuil_critique = float(seuil_critique) if seuil_critique else None
            kri.sens_evaluation_seuil = sens_evaluation_seuil
            kri.responsable_mesure_id = int(responsable_mesure_id) if responsable_mesure_id else None
            kri.categorie = categorie
            kri.source_donnees = source_donnees
            kri.notes_internes = notes_internes
            kri.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Journaliser l'action
            log_activity(current_user.id, 'modification_indicateur',
                        f"Modification de l'indicateur {kri.nom} ({kri.get_type_display()})",
                        'kri', kri.id)
            
            flash(f'{kri.get_type_display()} modifié avec succès', 'success')
            return redirect(url_for('detail_kri', kri_id=kri.id))
            
        except ValueError as e:
            db.session.rollback()
            flash(f'Erreur de format des données: {str(e)}', 'error')
            return redirect(url_for('modifier_kri', kri_id=kri_id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la modification: {str(e)}', 'error')
            return redirect(url_for('modifier_kri', kri_id=kri_id))
    
    # Méthode GET : afficher le formulaire pré-rempli
    return render_template('kri/form.html',
                         action='modifier',
                         kri=kri,
                         utilisateurs=utilisateurs,
                         risques_disponibles=risques_disponibles)

@app.route('/kri/<int:kri_id>/archiver', methods=['POST'])
@login_required
def archiver_kri(kri_id):
    """Archiver un KRI"""
    kri = KRI.query.get_or_404(kri_id)
    
    try:
        kri.est_actif = False
        kri.archived_at = datetime.utcnow()
        kri.archived_by = current_user.id
        kri.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash('KRI archivé avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'archivage: {str(e)}', 'error')
    
    return redirect(url_for('liste_kri'))

# Route pour restaurer un KRI archivé
@app.route('/kri/<int:kri_id>/restaurer', methods=['POST'])
@login_required
def restaurer_kri(kri_id):
    """Restaurer un KRI archivé"""
    kri = KRI.query.get_or_404(kri_id)
    
    if current_user.role != 'admin' and current_user.id != kri.archived_by:
        flash('Vous n\'êtes pas autorisé à restaurer ce KRI', 'error')
        return redirect(url_for('kris_archives'))
    
    try:
        kri.est_actif = True
        kri.archived_at = None
        kri.archived_by = None
        kri.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash('KRI restauré avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la restauration: {str(e)}', 'error')
    
    return redirect(url_for('kris_archives'))

# Route pour supprimer définitivement un KRI archivé
@app.route('/kri/<int:kri_id>/supprimer-definitivement', methods=['POST'])
@login_required
def supprimer_definitivement_kri(kri_id):
    """Supprimer définitivement un KRI archivé"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('kris_archives'))
    
    kri = KRI.query.get_or_404(kri_id)
    
    # Vérifier que le KRI est bien archivé
    if kri.est_actif:
        flash('Seuls les KRI archivés peuvent être supprimés définitivement', 'error')
        return redirect(url_for('kris_archives'))
    
    try:
        # Supprimer les mesures associées
        MesureKRI.query.filter_by(kri_id=kri_id).delete()
        
        # Supprimer le KRI
        db.session.delete(kri)
        db.session.commit()
        
        flash('KRI supprimé définitivement avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('kris_archives'))

# Route pour afficher les KRI archivés
@app.route('/kris/archives')
@login_required
def kris_archives():
    kris_archives = KRI.query.filter_by(est_actif=False).all()
    form = KRIForm()  # Formulaire pour le CSRF
    return render_template('kri/archives.html', kris=kris_archives, form=form)

# Route pour dupliquer un KRI
@app.route('/kri/<int:kri_id>/dupliquer', methods=['POST'])
@login_required
def dupliquer_kri(kri_id):
    kri_original = KRI.query.get_or_404(kri_id)
    
    try:
        # Compter les copies existantes
        copies_existantes = KRI.query.filter(
            KRI.nom.like(f"{kri_original.nom} (Copie%")
        ).count()
        
        nom_copie = f"{kri_original.nom} (Copie {copies_existantes + 1})" if copies_existantes > 0 else f"{kri_original.nom} (Copie)"
        
        nouveau_kri = KRI(
            risque_id=kri_original.risque_id,
            nom=nom_copie,
            description=kri_original.description,
            formule_calcul=kri_original.formule_calcul,
            unite_mesure=kri_original.unite_mesure,
            seuil_alerte=kri_original.seuil_alerte,
            seuil_critique=kri_original.seuil_critique,
            frequence_mesure=kri_original.frequence_mesure,
            responsable_mesure_id=kri_original.responsable_mesure_id,
            created_by=current_user.id
        )
        
        db.session.add(nouveau_kri)
        db.session.commit()
        
        flash(f'KRI dupliqué avec succès: {nom_copie}', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la duplication: {str(e)}', 'error')
    
    return redirect(url_for('liste_kri'))

# API pour récupérer les données d'un KRI spécifique
@app.route('/api/kri/<int:kri_id>')
@login_required
def api_get_kri(kri_id):
    """API pour récupérer les données d'un KRI spécifique"""
    try:
        kri = KRI.query.get_or_404(kri_id)
        
        return jsonify({
            'success': True,
            'kri': {
                'id': kri.id,
                'nom': kri.nom,
                'description': kri.description,
                'unite_mesure': kri.unite_mesure,
                'frequence_mesure': kri.frequence_mesure,
                'seuil_alerte': kri.seuil_alerte,
                'seuil_critique': kri.seuil_critique,
                'responsable_mesure_id': kri.responsable_mesure_id,
                'est_actif': kri.est_actif
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/kri/<int:kri_id>/detail')
@login_required
def detail_kri(kri_id):
    """Fiche détaillée d'un KRI avec historique complet"""
    kri = KRI.query.get_or_404(kri_id)
    
    # Récupérer toutes les mesures triées par date
    mesures = MesureKRI.query.filter_by(kri_id=kri_id)\
        .order_by(MesureKRI.date_mesure.desc())\
        .all()
    
    # Regrouper les mesures par période/campagne (ex: mensuel)
    mesures_par_periode = {}
    for mesure in mesures:
        # Format de période (ex: "Janvier 2024")
        periode = mesure.date_mesure.strftime('%B %Y')
        if periode not in mesures_par_periode:
            mesures_par_periode[periode] = []
        mesures_par_periode[periode].append(mesure)
    
    # Calculer les statistiques
    statistiques = {}
    if mesures:
        valeurs = [m.valeur for m in mesures]
        statistiques = {
            'moyenne': sum(valeurs) / len(valeurs),
            'minimum': min(valeurs),
            'maximum': max(valeurs),
            'tendance': calculer_tendance_kri(mesures),
            'nb_mesures': len(valeurs)
        }
    
    return render_template('kri/detail.html',
                         kri=kri,
                         mesures=mesures,
                         mesures_par_periode=mesures_par_periode,
                         statistiques=statistiques,
                         datetime=datetime)


# Route pour éditer une mesure (AJAX)
@app.route('/kri/mesure/<int:mesure_id>/editer', methods=['GET'])
@csrf.exempt  
@login_required
def editer_mesure_kri(mesure_id):
    """Retourner le formulaire d'édition d'une mesure (AJAX)"""
    mesure = MesureKRI.query.get_or_404(mesure_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            current_user.id == mesure.created_by):
        return jsonify({'error': 'Permission refusée'}), 403
    
    html = f'''
    <form method="POST" action="/kri/mesure/{mesure.id}/modifier">
        <!-- REMPLACER LE csrf_token PAR un champ vide -->
        <input type="hidden" name="no_csrf" value="1">
        
        <div class="mb-3">
            <label class="form-label">Valeur *</label>
            <div class="input-group">
                <input type="number" step="0.01" class="form-control" name="valeur" 
                       value="{mesure.valeur}" required>
                <span class="input-group-text">{mesure.kri.unite_mesure}</span>
            </div>
        </div>
        
        <div class="mb-3">
            <label class="form-label">Date de mesure *</label>
            <input type="date" class="form-control" name="date_mesure" 
                   value="{mesure.date_mesure.strftime('%Y-%m-%d')}" required>
        </div>
        
        <div class="mb-3">
            <label class="form-label">Commentaire</label>
            <textarea class="form-control" name="commentaire" rows="3">{mesure.commentaire or ''}</textarea>
        </div>
        
        <div class="d-flex gap-2 justify-content-end">
            <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Annuler</button>
            <button type="submit" class="btn btn-primary">Enregistrer</button>
        </div>
    </form>
    '''
    
    return html

# Route pour modifier une mesure (POST)
@app.route('/kri/mesure/<int:mesure_id>/modifier', methods=['POST'])
@csrf.exempt
@login_required
def modifier_mesure_kri(mesure_id):
    """Modifier une mesure existante"""
    mesure = MesureKRI.query.get_or_404(mesure_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            current_user.id == mesure.created_by):
        flash('Permission refusée', 'error')
        return redirect(request.referrer or url_for('detail_kri', kri_id=mesure.kri_id))
    
    try:
        mesure.valeur = float(request.form['valeur'])
        mesure.date_mesure = datetime.strptime(request.form['date_mesure'], '%Y-%m-%d')
        mesure.commentaire = request.form.get('commentaire', '')
        mesure.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        flash('Mesure modifiée avec succès', 'success')
        return redirect(request.referrer or url_for('detail_kri', kri_id=mesure.kri_id))
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la modification: {str(e)}', 'error')
        return redirect(request.referrer or url_for('detail_kri', kri_id=mesure.kri_id))

    
# Route pour supprimer une mesure
@app.route('/kri/mesure/<int:mesure_id>/supprimer', methods=['POST'])
@login_required
def supprimer_mesure_kri(mesure_id):
    """Supprimer une mesure"""
    mesure = MesureKRI.query.get_or_404(mesure_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            current_user.id == mesure.created_by):
        return jsonify({'success': False, 'error': 'Permission refusée'}), 403
    
    try:
        kri_id = mesure.kri_id
        db.session.delete(mesure)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Mesure supprimée avec succès'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# Route pour ajouter un fichier à un KRI
@app.route('/kri/<int:kri_id>/fichier/ajouter', methods=['POST'])
@login_required
def ajouter_fichier_kri(kri_id):
    """Ajouter un fichier à un KRI"""
    kri = KRI.query.get_or_404(kri_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            current_user.id == kri.created_by or
            current_user.id == kri.responsable_mesure_id):
        flash('Vous n\'avez pas les permissions pour ajouter un fichier', 'error')
        return redirect(url_for('detail_kri', kri_id=kri_id))
    
    if 'fichier' not in request.files:
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_kri', kri_id=kri_id))
    
    fichier = request.files['fichier']
    
    if fichier.filename == '':
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_kri', kri_id=kri_id))
    
    # Vérifier l'extension
    allowed_extensions = app.config['ALLOWED_EXTENSIONS']
    if '.' in fichier.filename:
        extension = fichier.filename.rsplit('.', 1)[1].lower()
        if extension not in allowed_extensions:
            flash(f'Extension non autorisée: {extension}', 'error')
            return redirect(url_for('detail_kri', kri_id=kri_id))
    
    # Vérifier la taille (max 10Mo)
    max_size = 10 * 1024 * 1024
    fichier.seek(0, 2)
    size = fichier.tell()
    fichier.seek(0)
    
    if size > max_size:
        flash(f'Fichier trop volumineux ({size/1024/1024:.2f} Mo). Maximum: 10 Mo', 'error')
        return redirect(url_for('detail_kri', kri_id=kri_id))
    
    # Sauvegarder le fichier
    nom_fichier = secure_filename(fichier.filename)
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    nom_unique = f"{timestamp}_{nom_fichier}"
    
    dossier = os.path.join(app.config['UPLOAD_FOLDER'], 'kri', str(kri_id))
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, nom_unique)
    
    fichier.save(chemin)
    
    # Enregistrer en base (vous devez créer un modèle FichierKRI similaire à FichierRisque)
    fichier_db = FichierKRI(
        kri_id=kri_id,
        nom_fichier=nom_fichier,
        chemin_fichier=chemin,
        type_fichier=fichier.content_type,
        taille=size,
        categorie=request.form.get('categorie', 'document'),
        description=request.form.get('description', ''),
        uploaded_by=current_user.id
    )
    
    db.session.add(fichier_db)
    db.session.commit()
    
    flash('Fichier ajouté avec succès', 'success')
    return redirect(url_for('detail_kri', kri_id=kri_id))

# Route pour télécharger un fichier
@app.route('/kri/fichier/<int:fichier_id>/telecharger')
@login_required
def telecharger_fichier_kri(fichier_id):
    """Télécharger un fichier attaché à un KRI"""
    fichier = FichierKRI.query.get_or_404(fichier_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            fichier.kri.created_by == current_user.id or
            current_user.id == fichier.uploaded_by):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('detail_kri', kri_id=fichier.kri_id))
    
    return send_file(fichier.chemin_fichier, 
                    as_attachment=True, 
                    download_name=fichier.nom_fichier)

# Route pour supprimer un fichier
@app.route('/kri/fichier/<int:fichier_id>/supprimer', methods=['POST'])
@login_required
def supprimer_fichier_kri(fichier_id):
    """Supprimer un fichier attaché à un KRI"""
    fichier = FichierKRI.query.get_or_404(fichier_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            fichier.kri.created_by == current_user.id or
            current_user.id == fichier.uploaded_by):
        return jsonify({'success': False, 'error': 'Permission refusée'}), 403
    
    try:
        # Supprimer le fichier physique
        if os.path.exists(fichier.chemin_fichier):
            os.remove(fichier.chemin_fichier)
        
        # Supprimer l'enregistrement en base
        db.session.delete(fichier)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500



@app.route('/kri/<int:kri_id>/ajouter-mesure-periodique', methods=['POST'])
@login_required
def ajouter_mesure_periodique(kri_id):
    """Ajouter une mesure périodique avec commentaire"""
    kri = KRI.query.get_or_404(kri_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            current_user.id == kri.responsable_mesure_id):
        flash('Vous n\'avez pas les permissions pour ajouter une mesure', 'error')
        return redirect(url_for('detail_kri', kri_id=kri_id))
    
    valeur = request.form.get('valeur')
    commentaire = request.form.get('commentaire', '')
    date_mesure = request.form.get('date_mesure', datetime.now().strftime('%Y-%m-%d'))
    
    if not valeur:
        flash('Veuillez saisir une valeur', 'error')
        return redirect(url_for('detail_kri', kri_id=kri_id))
    
    try:
        mesure = MesureKRI(
            kri_id=kri_id,
            valeur=float(valeur),
            date_mesure=datetime.strptime(date_mesure, '%Y-%m-%d'),
            commentaire=commentaire,
            created_by=current_user.id
        )
        
        db.session.add(mesure)
        db.session.commit()
        
        # Journaliser l'action
        log_activity(current_user.id, 'mesure_kri_ajoutee',
                    f'Ajout mesure KRI {kri.nom}: {valeur} {kri.unite_mesure}',
                    'kri', kri_id)
        
        flash('Mesure ajoutée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'ajout: {str(e)}', 'error')
    
    return redirect(url_for('detail_kri', kri_id=kri_id))

    
@app.route('/kri/<int:kri_id>/modifier', methods=['GET'])
@login_required
def afficher_modifier_kri(kri_id):
    """Afficher le formulaire de modification d'un KRI"""
    kri = KRI.query.get_or_404(kri_id)
    form = KRIForm(obj=kri)
    
    # Préparer les choix
    form.responsable_mesure_id.choices = [('', 'Sélectionnez un responsable')] + [(u.id, u.username) for u in User.query.all()]
    
    # Pré-remplir le formulaire
    if kri.responsable_mesure_id:
        form.responsable_mesure_id.data = kri.responsable_mesure_id
    
    return render_template('kri/modifier.html', form=form, kri=kri)
@app.route('/kri/<int:kri_id>/modifier', methods=['POST'])
@login_required
def traiter_modifier_kri(kri_id):
    """Traiter la modification d'un indicateur (KRI ou KPI)"""
    kri = KRI.query.get_or_404(kri_id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_kri') or 
            current_user.id == kri.created_by or
            current_user.id == kri.responsable_mesure_id):
        flash('Vous n\'avez pas les permissions pour modifier cet indicateur', 'error')
        return redirect(url_for('liste_kri'))
    
    try:
        # Récupérer les données du formulaire
        type_indicateur = request.form.get('type_indicateur', 'kri')
        risque_id = request.form.get('risque_id')
        nom = request.form.get('nom')
        description = request.form.get('description')
        formule_calcul = request.form.get('formule_calcul')
        unite_mesure = request.form.get('unite_mesure')
        frequence_mesure = request.form.get('frequence_mesure')
        seuil_alerte = request.form.get('seuil_alerte')
        seuil_critique = request.form.get('seuil_critique')
        sens_evaluation_seuil = request.form.get('sens_evaluation_seuil', 'superieur')
        responsable_mesure_id = request.form.get('responsable_mesure_id')
        categorie = request.form.get('categorie')
        source_donnees = request.form.get('source_donnees')
        notes_internes = request.form.get('notes_internes')
        
        # Validation
        if not nom:
            flash('Le nom de l\'indicateur est obligatoire', 'error')
            return redirect(url_for('modifier_kri', kri_id=kri_id))
        
        if not frequence_mesure:
            flash('La fréquence de mesure est obligatoire', 'error')
            return redirect(url_for('modifier_kri', kri_id=kri_id))
        
        # Vérifier si le risque est spécifié
        if risque_id:
            risque = Risque.query.get(int(risque_id))
            if not risque:
                flash('Risque non trouvé', 'error')
                return redirect(url_for('modifier_kri', kri_id=kri_id))
        
        # Sauvegarder les anciennes valeurs pour l'historique
        anciennes_valeurs = {
            'type_indicateur': kri.type_indicateur,
            'nom': kri.nom,
            'seuil_alerte': kri.seuil_alerte,
            'seuil_critique': kri.seuil_critique,
            'sens_evaluation_seuil': kri.sens_evaluation_seuil
        }
        
        # Mettre à jour l'indicateur
        kri.type_indicateur = type_indicateur
        kri.risque_id = int(risque_id) if risque_id else None
        kri.nom = nom
        kri.description = description
        kri.formule_calcul = formule_calcul
        kri.unite_mesure = unite_mesure
        kri.frequence_mesure = frequence_mesure
        kri.seuil_alerte = float(seuil_alerte) if seuil_alerte else None
        kri.seuil_critique = float(seuil_critique) if seuil_critique else None
        kri.sens_evaluation_seuil = sens_evaluation_seuil
        kri.responsable_mesure_id = int(responsable_mesure_id) if responsable_mesure_id else None
        kri.categorie = categorie
        kri.source_donnees = source_donnees
        kri.notes_internes = notes_internes
        kri.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # Journaliser l'action
        log_activity(current_user.id, 'modification_indicateur',
                    f"Modification de l'indicateur {kri.nom} ({kri.get_type_display()})",
                    'kri', kri.id)
        
        flash(f'{kri.get_type_display()} modifié avec succès', 'success')
        return redirect(url_for('detail_kri', kri_id=kri.id))
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la modification: {str(e)}', 'error')
        return redirect(url_for('modifier_kri', kri_id=kri_id))

@app.route('/kri/creer-depuis-liste', methods=['POST'])
@login_required
def creer_kri_depuis_liste():
    """Créer un indicateur (KRI ou KPI) depuis la liste"""
    
    # Récupération des données
    type_indicateur = request.form.get('type_indicateur', 'kri')
    risque_id = request.form.get('risque_id')
    nom = request.form.get('nom')
    description = request.form.get('description')
    formule_calcul = request.form.get('formule_calcul')
    unite_mesure = request.form.get('unite_mesure')
    frequence_mesure = request.form.get('frequence_mesure')
    seuil_alerte = request.form.get('seuil_alerte')
    seuil_critique = request.form.get('seuil_critique')
    sens_evaluation_seuil = request.form.get('sens_evaluation_seuil', 'superieur')
    responsable_mesure_id = request.form.get('responsable_mesure_id')
    categorie = request.form.get('categorie')
    source_donnees = request.form.get('source_donnees')
    notes_internes = request.form.get('notes_internes')
    
    # Validation
    if not nom:
        flash('Le nom de l\'indicateur est obligatoire', 'error')
        return redirect(url_for('liste_kri'))
    
    if not frequence_mesure:
        flash('La fréquence de mesure est obligatoire', 'error')
        return redirect(url_for('liste_kri'))
    
    # Vérifier si un risque est spécifié
    risque = None
    if risque_id:
        risque = Risque.query.get(int(risque_id))
        if not risque:
            flash('Risque non trouvé', 'error')
            return redirect(url_for('liste_kri'))
        
        # Pour les KRI, vérifier s'il y a déjà un KRI pour ce risque
        if type_indicateur == 'kri':
            kri_existant = KRI.query.filter_by(
                risque_id=int(risque_id), 
                type_indicateur='kri',
                est_actif=True
            ).first()
            
            if kri_existant:
                flash(f'Un KRI existe déjà pour le risque {risque.reference}', 'warning')
                # On peut quand même créer, mais on prévient l'utilisateur
    
    # Créer l'indicateur
    kri = KRI(
        type_indicateur=type_indicateur,
        risque_id=int(risque_id) if risque_id else None,
        nom=nom,
        description=description,
        formule_calcul=formule_calcul,
        unite_mesure=unite_mesure,
        frequence_mesure=frequence_mesure,
        seuil_alerte=float(seuil_alerte) if seuil_alerte else None,
        seuil_critique=float(seuil_critique) if seuil_critique else None,
        sens_evaluation_seuil=sens_evaluation_seuil,
        responsable_mesure_id=int(responsable_mesure_id) if responsable_mesure_id else None,
        categorie=categorie,
        source_donnees=source_donnees,
        notes_internes=notes_internes,
        created_by=current_user.id
    )
    
    try:
        db.session.add(kri)
        db.session.commit()
        
        # Journaliser l'action
        log_activity(current_user.id, 'creation_indicateur',
                    f"Création de l'indicateur {kri.nom} ({kri.get_type_display()})",
                    'kri', kri.id)
        
        type_affichage = kri.get_type_display()
        if risque:
            message = f'{type_affichage} "{nom}" créé avec succès pour le risque {risque.reference}'
        else:
            message = f'{type_affichage} "{nom}" créé avec succès'
        
        flash(message, 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    # Redirection selon le contexte
    if risque_id:
        return redirect(url_for('detail_risque', id=risque_id))
    else:
        return redirect(url_for('liste_kri'))


# Route unifiée pour archiver/restaurer
@app.route('/kri/<int:kri_id>/changer-statut', methods=['POST'])
@login_required
def changer_statut_kri(kri_id):
    kri = KRI.query.get_or_404(kri_id)
    action = request.form.get('action')
    
    try:
        if action == 'archiver':
            kri.est_actif = False
            kri.archived_at = datetime.utcnow()
            kri.archived_by = current_user.id
            message = 'KRI archivé avec succès'
            redirect_url = 'liste_kri'
            
        elif action == 'restaurer':
            kri.est_actif = True
            kri.archived_at = None
            kri.archived_by = None
            message = 'KRI restauré avec succès'
            redirect_url = 'kris_archives'
        else:
            flash('Action non reconnue', 'error')
            return redirect(request.referrer or url_for('liste_kri'))
        
        kri.updated_at = datetime.utcnow()
        db.session.commit()
        flash(message, 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'opération: {str(e)}', 'error')
        redirect_url = 'liste_kri'
    
    return redirect(url_for(redirect_url))


def synchroniser_kri_apres_modification(kri_id, action_type, user_id):
    """Synchroniser les données après modification d'un KRI"""
    try:
        kri = KRI.query.get(kri_id)
        if not kri:
            return False
        
        print(f"🔄 Synchronisation KRI {kri_id} après {action_type}")
        
        # Mettre à jour les indicateurs liés
        if kri.risque:
            # Recalculer les tendances
            kri.tendance = calculer_tendance_kri(kri.mesures)
            
            # Mettre à jour le timestamp
            kri.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # Synchronisation globale si nécessaire
        from utils import synchroniser_donnees_globales
        synchroniser_donnees_globales()
        
        print(f"✅ KRI {kri_id} synchronisé avec succès")
        return True
        
    except Exception as e:
        print(f"❌ Erreur synchronisation KRI {kri_id}: {str(e)}")
        return False

@app.route('/risque/<int:id>/evaluation-triphase', methods=['GET', 'POST'])
@login_required
def evaluer_risque_triphase(id):
    risque = Risque.query.get_or_404(id)
    form = EvaluationTriPhaseForm()
    
    # Récupérer tous les utilisateurs éligibles
    users = User.query.filter(User.is_active == True).all()
    form.referent_pre_evaluation_id.choices = [(0, 'Sélectionnez un référent...')] + [(u.id, f"{u.username} - {u.role}") for u in users]
    
    # Récupérer tous les risques de la même cartographie
    risques_cartographie = Risque.query.filter_by(
        cartographie_id=risque.cartographie_id
    ).order_by(
        Risque.is_archived.asc(),
        Risque.reference.asc()
    ).all()
    
    # ========== GESTION DE LA CAMPAGNE ==========
    # Récupérer la campagne active de la cartographie
    campagne_active = CampagneEvaluation.query.filter_by(
        cartographie_id=risque.cartographie_id,
        statut='en_cours'
    ).first()
    
    if not campagne_active:
        # Créer une campagne par défaut si aucune n'existe
        annee_courante = datetime.now().year
        campagne_active = CampagneEvaluation(
            cartographie_id=risque.cartographie_id,
            nom=f"Campagne {annee_courante}",
            description=f"Évaluation annuelle {annee_courante}",
            date_debut=datetime.now().date(),
            statut='en_cours',
            created_by=current_user.id
        )
        db.session.add(campagne_active)
        db.session.commit()
        print(f"✅ Campagne par défaut créée: {campagne_active.nom}")
    
    # Récupérer l'évaluation en cours pour cette campagne
    evaluation_en_cours = EvaluationRisque.query.filter_by(
        risque_id=id,
        campagne_id=campagne_active.id
    ).first()
    
    # Gestion de la soumission du formulaire
    if request.method == 'POST':
        print(f"📨 Formulaire soumis avec méthode: {request.form}")
        print(f"🎯 Campagne active: {campagne_active.nom}")
        
        try:
            # Détection robuste du bouton soumis
            bouton_soumis = None
            
            # Chercher dans les valeurs des boutons
            for key, value in request.form.items():
                print(f"🔍 {key} = {value}")
                if value in ['submit_phase1', 'submit_phase2', 'submit_phase3']:
                    bouton_soumis = value
                    break
            
            print(f"🎯 BOUTON SOUMIS DÉTECTÉ: {bouton_soumis}")

            if not bouton_soumis:
                # Dernière tentative : analyser les champs présents
                if 'impact_conf' in request.form or 'campagne_nom' in request.form:
                    bouton_soumis = 'submit_phase3'
                    print("🔄 Phase détectée: Phase 3 (confirmation)")
                elif 'impact_val' in request.form or 'statut_validation' in request.form:
                    bouton_soumis = 'submit_phase2'
                    print("🔄 Phase détectée: Phase 2 (validation)")
                else:
                    bouton_soumis = 'submit_phase1'
                    print("🔄 Phase détectée: Phase 1 (pré-évaluation)")

            if bouton_soumis == 'submit_phase1':
                # ========== PHASE 1: Pré-évaluation ==========
                print("🔄 Traitement Phase 1...")
                
                # Récupération robuste des données
                try:
                    impact_pre = int(request.form.get('impact_pre', 0))
                except (ValueError, TypeError):
                    impact_pre = 0
                
                try:
                    probabilite_pre = int(request.form.get('probabilite_pre', 0))
                except (ValueError, TypeError):
                    probabilite_pre = 0
                
                try:
                    niveau_maitrise_str = request.form.get('niveau_maitrise_pre', '3')
                    if niveau_maitrise_str == 'None' or not niveau_maitrise_str:
                        niveau_maitrise_pre = 3
                    else:
                        niveau_maitrise_pre = int(niveau_maitrise_str)
                except (ValueError, TypeError):
                    niveau_maitrise_pre = 3
                
                referent_id = request.form.get('referent_pre_evaluation_id')
                commentaire = request.form.get('commentaire_pre_evaluation', '')
                
                print(f"📊 Données Phase 1 - Impact: {impact_pre}, Probabilité: {probabilite_pre}, Maîtrise: {niveau_maitrise_pre}")
                
                # Validation
                if impact_pre == 0 or probabilite_pre == 0:
                    flash('Veuillez sélectionner l\'impact et la probabilité', 'error')
                    return redirect(url_for('evaluer_risque_triphase', id=id))
                
                # Calcul du score et niveau
                score_risque = impact_pre * probabilite_pre
                niveau_risque, couleur = calculer_niveau_risque(impact_pre, probabilite_pre)
                
                print(f"📈 Score calculé: {score_risque}, Niveau: {niveau_risque}")
                
                if evaluation_en_cours:
                    # Mettre à jour l'évaluation existante dans la campagne
                    print(f"📝 Mise à jour évaluation dans campagne {campagne_active.nom}")
                    evaluation_en_cours.referent_pre_evaluation_id = int(referent_id) if referent_id and referent_id != '0' else None
                    evaluation_en_cours.date_pre_evaluation = datetime.utcnow()
                    evaluation_en_cours.impact_pre = impact_pre
                    evaluation_en_cours.probabilite_pre = probabilite_pre
                    evaluation_en_cours.niveau_maitrise_pre = niveau_maitrise_pre
                    evaluation_en_cours.commentaire_pre_evaluation = commentaire
                    evaluation_en_cours.score_risque = score_risque
                    evaluation_en_cours.niveau_risque = niveau_risque
                    evaluation_en_cours.statut_validation = 'en_attente'
                    evaluation_en_cours.updated_at = datetime.utcnow()
                    
                    db.session.commit()
                    print(f"✅ Évaluation mise à jour dans campagne: {evaluation_en_cours.id}")
                else:
                    # CRÉER UNE NOUVELLE ÉVALUATION DANS LA CAMPAGNE
                    print(f"🆕 Création nouvelle évaluation dans campagne {campagne_active.nom}")
                    evaluation = EvaluationRisque(
                        risque_id=id,
                        campagne_id=campagne_active.id,
                        referent_pre_evaluation_id=int(referent_id) if referent_id and referent_id != '0' else None,
                        date_pre_evaluation=datetime.utcnow(),
                        impact_pre=impact_pre,
                        probabilite_pre=probabilite_pre,
                        niveau_maitrise_pre=niveau_maitrise_pre,
                        commentaire_pre_evaluation=commentaire,
                        score_risque=score_risque,
                        niveau_risque=niveau_risque,
                        statut_validation='en_attente',
                        created_by=current_user.id
                    )
                    
                    db.session.add(evaluation)
                    db.session.commit()
                    evaluation_en_cours = evaluation
                    print(f"✅ Nouvelle évaluation créée dans campagne: {evaluation.id}")
                
                flash(f'✅ Pré-évaluation enregistrée dans la campagne "{campagne_active.nom}"', 'success')
                return redirect(url_for('evaluer_risque_triphase', id=id))
            
            elif bouton_soumis == 'submit_phase2':
                # ========== PHASE 2: Validation ==========
                print("🔄 Traitement Phase 2...")
                
                if not evaluation_en_cours:
                    flash('❌ Aucune évaluation trouvée dans cette campagne. Veuillez dabord compléter la Phase 1.', 'error')
                    return redirect(url_for('evaluer_risque_triphase', id=id))
                
                # Récupération des données
                statut_validation = request.form.get('statut_validation', 'en_attente')
                
                try:
                    impact_val = int(request.form.get('impact_val', 0))
                except (ValueError, TypeError):
                    impact_val = 0
                
                try:
                    probabilite_val = int(request.form.get('probabilite_val', 0))
                except (ValueError, TypeError):
                    probabilite_val = 0
                
                try:
                    niveau_maitrise_val = int(request.form.get('niveau_maitrise_val', 0))
                except (ValueError, TypeError):
                    niveau_maitrise_val = 0
                
                commentaire_validation = request.form.get('commentaire_validation', '')
                
                print(f"📊 Données Phase 2 - Statut: {statut_validation}, Impact ajusté: {impact_val}, Probabilité ajustée: {probabilite_val}")
                
                # Calculer les scores finaux
                impact_final = impact_val if impact_val > 0 else evaluation_en_cours.impact_pre
                probabilite_final = probabilite_val if probabilite_val > 0 else evaluation_en_cours.probabilite_pre
                niveau_maitrise_final = niveau_maitrise_val if niveau_maitrise_val > 0 else evaluation_en_cours.niveau_maitrise_pre
                
                score_risque = impact_final * probabilite_final
                niveau_risque, couleur = calculer_niveau_risque(impact_final, probabilite_final)
                
                print(f"🎯 Scores finaux - Impact: {impact_final}, Probabilité: {probabilite_final}, Score: {score_risque}")
                
                # Mettre à jour l'évaluation
                evaluation_en_cours.validateur_id = current_user.id
                evaluation_en_cours.date_validation = datetime.utcnow()
                evaluation_en_cours.impact_val = impact_val if impact_val > 0 else None
                evaluation_en_cours.probabilite_val = probabilite_val if probabilite_val > 0 else None
                evaluation_en_cours.niveau_maitrise_val = niveau_maitrise_val if niveau_maitrise_val > 0 else None
                evaluation_en_cours.score_risque = score_risque
                evaluation_en_cours.niveau_risque = niveau_risque
                evaluation_en_cours.commentaire_validation = commentaire_validation
                evaluation_en_cours.statut_validation = statut_validation
                evaluation_en_cours.updated_at = datetime.utcnow()
                
                db.session.commit()
                
                print("✅ Phase 2 validée avec succès")
                flash('✅ Évaluation validée avec succès', 'success')
                return redirect(url_for('evaluer_risque_triphase', id=id))
            
            elif bouton_soumis == 'submit_phase3':
                # ========== PHASE 3: Confirmation finale ==========
                print("🔄 Traitement Phase 3...")
                
                if not evaluation_en_cours:
                    flash('❌ Aucune évaluation trouvée dans cette campagne. Veuillez dabord compléter les Phases 1 et 2.', 'error')
                    return redirect(url_for('evaluer_risque_triphase', id=id))
                
                # Récupération des données
                try:
                    impact_conf = int(request.form.get('impact_conf', 0))
                except (ValueError, TypeError):
                    impact_conf = 0
                
                try:
                    probabilite_conf = int(request.form.get('probabilite_conf', 0))
                except (ValueError, TypeError):
                    probabilite_conf = 0
                
                try:
                    niveau_maitrise_conf = int(request.form.get('niveau_maitrise_conf', 0))
                except (ValueError, TypeError):
                    niveau_maitrise_conf = 0
                
                commentaire_confirmation = request.form.get('commentaire_confirmation', '')
                campagne_nom = request.form.get('campagne_nom', '')
                campagne_date_debut = request.form.get('campagne_date_debut')
                campagne_date_fin = request.form.get('campagne_date_fin')
                campagne_objectif = request.form.get('campagne_objectif', '')
                
                print(f"📊 Données Phase 3 - Impact final: {impact_conf}, Probabilité finale: {probabilite_conf}")
                
                # Appliquer les ajustements finaux
                impact_val = evaluation_en_cours.impact_val or evaluation_en_cours.impact_pre
                probabilite_val = evaluation_en_cours.probabilite_val or evaluation_en_cours.probabilite_pre
                
                impact_final = impact_conf if impact_conf > 0 else impact_val
                probabilite_final = probabilite_conf if probabilite_conf > 0 else probabilite_val
                niveau_maitrise_final = niveau_maitrise_conf if niveau_maitrise_conf > 0 else (evaluation_en_cours.niveau_maitrise_val or evaluation_en_cours.niveau_maitrise_pre)
                
                score_risque = impact_final * probabilite_final
                niveau_risque, couleur = calculer_niveau_risque(impact_final, probabilite_final)
                
                print(f"🎯 Scores confirmés - Impact: {impact_final}, Probabilité: {probabilite_final}, Score: {score_risque}")
                
                # Mettre à jour l'évaluation
                evaluation_en_cours.impact_conf = impact_conf if impact_conf > 0 else None
                evaluation_en_cours.probabilite_conf = probabilite_conf if probabilite_conf > 0 else None
                evaluation_en_cours.niveau_maitrise_conf = niveau_maitrise_conf if niveau_maitrise_conf > 0 else None
                evaluation_en_cours.score_risque = score_risque
                evaluation_en_cours.niveau_risque = niveau_risque
                evaluation_en_cours.evaluateur_final_id = current_user.id
                evaluation_en_cours.date_confirmation = datetime.utcnow()
                evaluation_en_cours.commentaire_confirmation = commentaire_confirmation
                evaluation_en_cours.updated_at = datetime.utcnow()
                
                # Informations de campagne (pour compatibilité)
                if campagne_nom:
                    evaluation_en_cours.campagne_nom = campagne_nom
                if campagne_date_debut:
                    evaluation_en_cours.campagne_date_debut = datetime.strptime(campagne_date_debut, '%Y-%m-%d').date()
                if campagne_date_fin:
                    evaluation_en_cours.campagne_date_fin = datetime.strptime(campagne_date_fin, '%Y-%m-%d').date()
                if campagne_objectif:
                    evaluation_en_cours.campagne_objectif = campagne_objectif
                
                db.session.commit()
                
                print("✅ Phase 3 confirmée avec succès")
                flash(f'🎉 Évaluation confirmée dans la campagne "{campagne_active.nom}" !', 'success')
                return redirect(url_for('detail_risque', id=id))
            else:
                print("❌ Aucun bouton de phase détecté!")
                flash('❌ Erreur: Impossible de déterminer laction à effectuer', 'error')
                
        except Exception as e:
            db.session.rollback()
            print(f"❌ Erreur lors de l'enregistrement: {str(e)}")
            import traceback
            traceback.print_exc()
            flash(f'❌ Erreur: {str(e)}', 'error')
    
    # Déterminer la phase actuelle
    phase_actuelle = 'phase1'
    if evaluation_en_cours:
        if evaluation_en_cours.date_confirmation:
            phase_actuelle = 'termine'
        elif evaluation_en_cours.date_validation:
            phase_actuelle = 'phase3'
        elif evaluation_en_cours.date_pre_evaluation:
            phase_actuelle = 'phase2'
    
    print(f"🎯 PHASE ACTUELLE: {phase_actuelle}")
    print(f"🎯 CAMPAGNE: {campagne_active.nom}")

    # Pré-remplir le formulaire avec les données existantes
    if evaluation_en_cours:
        form.referent_pre_evaluation_id.data = evaluation_en_cours.referent_pre_evaluation_id or 0
        form.impact_pre.data = evaluation_en_cours.impact_pre or 0
        form.probabilite_pre.data = evaluation_en_cours.probabilite_pre or 0
        form.niveau_maitrise_pre.data = evaluation_en_cours.niveau_maitrise_pre or 0
        form.commentaire_pre_evaluation.data = evaluation_en_cours.commentaire_pre_evaluation or ''

    return render_template('cartographie/evaluation_triphase.html',
                         form=form,
                         risque=risque,
                         campagne_active=campagne_active,
                         evaluation_en_cours=evaluation_en_cours,
                         phase_actuelle=phase_actuelle,
                         referents=users,
                         risques_cartographie=risques_cartographie)

@app.route('/cartographie/<int:id>/nouvelle-campagne', methods=['GET', 'POST'])
@login_required
def nouvelle_campagne_cartographie(id):
    """Créer une nouvelle campagne d'évaluation pour une cartographie"""
    cartographie = Cartographie.query.get_or_404(id)
    
    if request.method == 'POST':
        nom = request.form.get('nom', '').strip()
        if not nom:
            flash('Le nom de la campagne est obligatoire', 'error')
            return redirect(url_for('nouvelle_campagne_cartographie', id=id))
        
        # Terminer l'ancienne campagne active si elle existe
        ancienne_campagne = CampagneEvaluation.query.filter_by(
            cartographie_id=id,
            statut='en_cours'
        ).first()
        
        if ancienne_campagne:
            ancienne_campagne.statut = 'terminee'
            ancienne_campagne.date_fin = datetime.now().date()
            db.session.add(ancienne_campagne)
        
        # Créer la nouvelle campagne
        nouvelle_campagne = CampagneEvaluation(
            cartographie_id=id,
            nom=nom,
            description=request.form.get('description', ''),
            date_debut=datetime.now().date(),
            statut='en_cours',
            created_by=current_user.id
        )
        
        db.session.add(nouvelle_campagne)
        db.session.commit()
        
        flash(f'✅ Nouvelle campagne "{nom}" créée avec succès', 'success')
        return redirect(url_for('detail_cartographie', id=id))
    
    return render_template('cartographie/nouvelle_campagne.html', cartographie=cartographie)


@app.route('/cartographie/<int:cartographie_id>/changer-campagne/<int:campagne_id>')
@login_required
def changer_campagne_cartographie(cartographie_id, campagne_id):
    """Changer la campagne active d'une cartographie"""
    cartographie = Cartographie.query.get_or_404(cartographie_id)
    campagne = CampagneEvaluation.query.get_or_404(campagne_id)
    
    # Vérifier que la campagne appartient à la cartographie
    if campagne.cartographie_id != cartographie_id:
        flash('Cette campagne ne correspond pas à cette cartographie', 'error')
        return redirect(url_for('detail_cartographie', id=cartographie_id))
    
    # Activer cette campagne (et désactiver les autres)
    CampagneEvaluation.query.filter_by(
        cartographie_id=cartographie_id,
        statut='en_cours'
    ).update({'statut': 'terminee'})
    
    campagne.statut = 'en_cours'
    db.session.commit()
    
    flash(f'✅ Campagne "{campagne.nom}" activée', 'success')
    return redirect(url_for('detail_cartographie', id=cartographie_id))


@app.route('/cartographie/<int:cartographie_id>/cloturer-campagne')
@login_required
def cloturer_campagne_cartographie(cartographie_id):
    """Clôturer la campagne active d'une cartographie"""
    cartographie = Cartographie.query.get_or_404(cartographie_id)
    
    campagne_active = CampagneEvaluation.query.filter_by(
        cartographie_id=cartographie_id,
        statut='en_cours'
    ).first()
    
    if not campagne_active:
        flash('Aucune campagne active à clôturer', 'error')
        return redirect(url_for('detail_cartographie', id=cartographie_id))
    
    campagne_active.statut = 'terminee'
    campagne_active.date_fin = datetime.now().date()
    db.session.commit()
    
    flash(f'✅ Campagne "{campagne_active.nom}" clôturée', 'success')
    return redirect(url_for('detail_cartographie', id=cartographie_id))



def calculer_niveau_risque(impact, probabilite):
    """Calculer le niveau de risque basé sur l'impact et la probabilité"""
    score = impact * probabilite
    
    if score <= 4:
        return 'Faible', 'success'
    elif score <= 9:
        return 'Moyen', 'warning'
    elif score <= 16:
        return 'Élevé', 'danger'
    else:
        return 'Critique', 'dark'


def get_niveau_impact(niveau):
    """Retourne la description de l'impact"""
    descriptions = {
        1: "Négligeable - Impact minime sur les objectifs",
        2: "Mineur - Impact limité sur les objectifs", 
        3: "Modéré - Impact significatif sur les objectifs",
        4: "Important - Impact majeur sur les objectifs",
        5: "Critique - Impact catastrophique sur les objectifs"
    }
    return descriptions.get(niveau, "Niveau inconnu")


def get_niveau_probabilite(niveau):
    """Retourne la description de la probabilité"""
    descriptions = {
        1: "Très rare - Moins d'une fois par an",
        2: "Rare - Une fois par an", 
        3: "Possible - Plusieurs fois par an",
        4: "Probable - Une fois par mois",
        5: "Très probable - Une fois par semaine ou plus"
    }
    return descriptions.get(niveau, "Niveau inconnu")


def get_niveau_maitrise(niveau):
    """Retourne la description du niveau de maîtrise"""
    descriptions = {
        1: "Insuffisant - Contrôles inexistants ou inefficaces",
        2: "Partiel - Contrôles basiques, couverture limitée", 
        3: "Adéquat - Contrôles standard, couverture acceptable",
        4: "Bon - Contrôles robustes, couverture étendue",
        5: "Excellent - Contrôles optimisés, couverture complète"
    }
    return descriptions.get(niveau, "Niveau inconnu")


# ------------------------------------------------------------
# Rendre les fonctions disponibles dans Jinja
# ------------------------------------------------------------

app.jinja_env.globals['get_niveau_impact'] = get_niveau_impact
app.jinja_env.globals['get_niveau_probabilite'] = get_niveau_probabilite
app.jinja_env.globals['get_niveau_maitrise'] = get_niveau_maitrise
app.jinja_env.globals['calculer_niveau_risque'] = calculer_niveau_risque

@app.route('/risque/modifier-reference/<int:id>', methods=['POST'])
@csrf.exempt  # <-- AJOUTEZ CETTE LIGNE
@login_required
def modifier_reference_risque(id):
    """Modifier la référence d'un risque"""
    risque = Risque.query.get_or_404(id)
    nouvelle_reference = request.form.get('reference', '').strip()
    
    if nouvelle_reference:
        risque.reference = nouvelle_reference
        db.session.commit()
        flash('Référence modifiée avec succès', 'success')
    else:
        flash('La référence ne peut pas être vide', 'error')
    
    return redirect(url_for('detail_risque', id=id))


@app.route('/risque/<int:id>/nouvelle-campagne', methods=['GET', 'POST'])
@login_required
def nouvelle_campagne_evaluation(id):
    """Démarrer une nouvelle campagne d'évaluation"""
    risque = Risque.query.get_or_404(id)
    
    # Créer un formulaire simple pour la nouvelle campagne
    from flask_wtf import FlaskForm
    from wtforms import StringField, DateField, TextAreaField, SubmitField
    from wtforms.validators import DataRequired
    
    class NouvelleCampagneForm(FlaskForm):
        campagne_nom = StringField('Nom de la campagne', validators=[DataRequired()])
        campagne_date_debut = DateField('Date de début', format='%Y-%m-%d')
        campagne_date_fin = DateField('Date de fin (optionnel)', format='%Y-%m-%d')
        campagne_objectif = TextAreaField('Objectif (optionnel)')
        submit = SubmitField('Créer la campagne')
    
    form = NouvelleCampagneForm()
    
    if request.method == 'POST':
        # Créer une nouvelle évaluation
        evaluation = EvaluationRisque(
            risque_id=id,
            campagne_nom=request.form.get('campagne_nom', ''),
            statut_validation='en_attente',
            created_by=current_user.id
        )
        
        # Si une date de début est fournie
        if request.form.get('campagne_date_debut'):
            evaluation.campagne_date_debut = datetime.strptime(
                request.form.get('campagne_date_debut'), 
                '%Y-%m-%d'
            ).date()
        
        # Si une date de fin est fournie
        if request.form.get('campagne_date_fin'):
            evaluation.campagne_date_fin = datetime.strptime(
                request.form.get('campagne_date_fin'), 
                '%Y-%m-%d'
            ).date()
        
        # Objectif
        evaluation.campagne_objectif = request.form.get('campagne_objectif', '')
        
        db.session.add(evaluation)
        db.session.commit()
        
        flash('✅ Nouvelle campagne d\'évaluation créée', 'success')
        return redirect(url_for('evaluer_risque_triphase', id=id))
    
    return render_template('cartographie/nouvelle_campagne.html', 
                         risque=risque, 
                         form=form)  # AJOUTER form ici

# ------------------------------------------------------------
# Route : Nouvelle évaluation
# ------------------------------------------------------------
@app.route('/api/kri/synchroniser', methods=['POST'])
@login_required
def synchroniser_kri_manuel():
    """Synchronisation manuelle des KRI"""
    try:
        from utils import synchroniser_kri_automatique
        success = synchroniser_kri_automatique()
        
        if success:
            return jsonify({
                'success': True,
                'message': 'KRI synchronisés avec succès',
                'timestamp': datetime.utcnow().isoformat()
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Erreur lors de la synchronisation'
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
    
@app.route('/api/risque/<int:risque_id>/kri')
@login_required
def api_kri_risque(risque_id):
    """API pour récupérer les KRI d'un risque spécifique"""
    try:
        risque = Risque.query.get_or_404(risque_id)
        kri = KRI.query.filter_by(risque_id=risque_id).first()
        
        if kri:
            # Récupérer les dernières mesures
            derniere_mesure = MesureKRI.query.filter_by(kri_id=kri.id).order_by(MesureKRI.date_mesure.desc()).first()
            
            kri_data = {
                'existe': True,
                'id': kri.id,
                'nom': kri.nom,
                'description': kri.description,
                'unite_mesure': kri.unite_mesure,
                'frequence_mesure': kri.frequence_mesure,
                'seuil_alerte': kri.seuil_alerte,
                'seuil_critique': kri.seuil_critique,
                'responsable_mesure': kri.responsable_mesure.username if kri.responsable_mesure else None,
                'est_actif': kri.est_actif,
                'derniere_mesure': {
                    'valeur': derniere_mesure.valeur if derniere_mesure else None,
                    'date_mesure': derniere_mesure.date_mesure.isoformat() if derniere_mesure else None,
                    'commentaire': derniere_mesure.commentaire if derniere_mesure else None
                } if derniere_mesure else None,
                'tendance': calculer_tendance_kri(kri.mesures) if kri.mesures else 'stable'
            }
        else:
            kri_data = {
                'existe': False,
                'message': 'Aucun KRI associé à ce risque'
            }
        
        return jsonify({
            'success': True,
            'risque_reference': risque.reference,
            'kri': kri_data
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/risque/<int:id>/nouvelle-evaluation', methods=['POST'])
@login_required
@csrf.exempt
def nouvelle_evaluation_risque(id):
    """Démarrer une nouvelle évaluation basée sur une évaluation existante"""
    risque = Risque.query.get_or_404(id)
    evaluation_id = request.form.get('evaluation_id')
    
    try:
        # Si une évaluation spécifique est fournie, la dupliquer
        if evaluation_id:
            evaluation_source = EvaluationRisque.query.get_or_404(evaluation_id)
            
            # Créer une nouvelle évaluation basée sur l'existante
            nouvelle_evaluation = EvaluationRisque(
                risque_id=id,
                referent_pre_evaluation_id=evaluation_source.referent_pre_evaluation_id,
                impact_pre=evaluation_source.impact_pre,
                probabilite_pre=evaluation_source.probabilite_pre,
                niveau_maitrise_pre=evaluation_source.niveau_maitrise_pre,
                commentaire_pre_evaluation=evaluation_source.commentaire_pre_evaluation,
                score_risque=evaluation_source.score_risque,
                niveau_risque=evaluation_source.niveau_risque,
                statut_validation='en_attente',
                created_by=current_user.id
            )
            
            db.session.add(nouvelle_evaluation)
            db.session.commit()
            
            flash('🔄 Nouvelle évaluation créée à partir de l\'historique', 'success')
        else:
            # Créer une évaluation vierge
            nouvelle_evaluation = EvaluationRisque(
                risque_id=id,
                type_evaluation='pre_evaluation',
                statut_validation='en_attente',
                created_by=current_user.id
            )
            
            db.session.add(nouvelle_evaluation)
            db.session.commit()
            
            flash('🆕 Nouvelle évaluation démarrée avec succès', 'success')
        
        return redirect(url_for('evaluer_risque_triphase', id=id))
        
    except Exception as e:
        db.session.rollback()
        flash(f'❌ Erreur lors du démarrage de la nouvelle évaluation: {str(e)}', 'error')
        return redirect(url_for('detail_risque', id=id))


@app.route('/kri/ajouter-mesure/<int:kri_id>', methods=['POST'])
@login_required
def ajouter_mesure_kri(kri_id):
    kri = KRI.query.get_or_404(kri_id)
    
    mesure = MesureKRI(
        kri_id=kri_id,
        valeur=float(request.form['valeur']),
        date_mesure=datetime.now(),
        commentaire=request.form.get('commentaire', ''),
        created_by=current_user.id
    )
    
    db.session.add(mesure)
    db.session.commit()
    flash('Mesure ajoutée avec succès', 'success')
    return redirect(url_for('liste_kri'))

@app.route('/api/processus/<int:processus_id>/etat-synchronisation')
@login_required
def api_etat_synchronisation_complet(processus_id):
    """API pour vérifier l'état de synchronisation - VERSION CORRIGÉE"""
    try:
        processus = Processus.query.get_or_404(processus_id)
        
        # Compter les étapes sans position
        etapes_sans_position = EtapeProcessus.query.filter_by(
            processus_id=processus_id
        ).filter(
            (EtapeProcessus.position_x == None) | (EtapeProcessus.position_y == None)
        ).count()
        
        total_etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).count()
        total_liens = LienProcessus.query.filter_by(processus_id=processus_id).count()
        
        # Statistiques complètes
        stats = {
            'processus_id': processus_id,
            'nom_processus': processus.nom,
            'total_etapes': total_etapes,
            'total_liens': total_liens,
            'etapes_sans_position': etapes_sans_position,
            'est_synchronise': etapes_sans_position == 0 and total_etapes > 0,
            'derniere_sync': processus.derniere_sync_organigramme.isoformat() if processus.derniere_sync_organigramme else None
        }
        
        return jsonify(stats)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500




# ============================================================================
# FILTRES JINJA2 PERSONNALISÉS
# ============================================================================

@app.template_filter('timesince')
def timesince_filter(dt, default="à l'instant"):
    """
    Retourne une chaîne représentant le temps écoulé depuis la date donnée.
    """
    if dt is None:
        return default
    
    now = datetime.utcnow()
    diff = now - dt
    
    seconds = diff.total_seconds()
    days = diff.days
    months = int(days / 30)
    years = int(days / 365)

    if years > 0:
        return f"il y a {years} an{'s' if years > 1 else ''}"
    elif months > 0:
        return f"il y a {months} mois"
    elif days > 0:
        return f"il y a {days} jour{'s' if days > 1 else ''}"
    elif seconds < 60:
        return "à l'instant"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        return f"il y a {minutes} minute{'s' if minutes > 1 else ''}"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f"il y a {hours} heure{'s' if hours > 1 else ''}"
    else:
        return dt.strftime('%d/%m/%Y')

@app.template_filter('max')
def max_filter(sequence, attribute=None):
    """
    Retourne l'élément maximum d'une séquence selon un attribut.
    """
    if not sequence:
        return None
    if attribute:
        return max(sequence, key=lambda x: getattr(x, attribute, 0))
    return max(sequence)

@app.template_filter('min')
def min_filter(sequence, attribute=None):
    """
    Retourne l'élément minimum d'une séquence selon un attribut.
    """
    if not sequence:
        return None
    if attribute:
        return min(sequence, key=lambda x: getattr(x, attribute, 0))
    return min(sequence)


@app.template_filter('min')
def min_filter(value, min_value=0):
    """
    Retourne la valeur minimum entre la valeur donnée et une valeur minimale.
    """
    try:
        return min(float(value), float(min_value))
    except (ValueError, TypeError):
        return value
    
@app.route('/processus/<int:id>')
@login_required
def detail_processus(id):
    """Page de détail centrée sur l'organigramme"""
    processus = Processus.query.get_or_404(id)
    users = User.query.all()
    
    # Calcul des statistiques en temps réel
    stats_organigramme = calculer_statistiques_organigramme(processus)
    
    return render_template('process/detail.html', 
                         processus=processus, 
                         users=users,
                         stats_organigramme=stats_organigramme)

def calculer_statistiques_organigramme(processus):
    """Calcule les statistiques pour l'organigramme"""
    # Compter les étapes avec position
    etapes_avec_position = [e for e in processus.etapes if e.position_x is not None and e.position_y is not None]
    
    # Calculer la complétude
    completude = 0
    if processus.etapes:
        completude = int((len(etapes_avec_position) / len(processus.etapes)) * 100)
    
    # Compter les types d'étapes
    types_etapes = {}
    for etape in processus.etapes:
        type_etape = etape.type_etape or 'action'
        if type_etape not in types_etapes:
            types_etapes[type_etape] = 0
        types_etapes[type_etape] += 1
    
    return {
        'total_etapes': len(processus.etapes),
        'total_liens': len(processus.liens),
        'total_zones_risque': len(processus.zones_risque_organigramme),
        'types_etapes': types_etapes,
        'completude': completude,
        'etapes_avec_position': len(etapes_avec_position),
        'etapes_sans_position': len(processus.etapes) - len(etapes_avec_position)
    }



@app.route('/veille')
@login_required
def veille_reglementaire():
    """Page principale de la veille réglementaire"""
    # Récupérer uniquement les veilles actives et non archivées
    veilles = VeilleReglementaire.query.filter_by(is_active=True, is_archived=False).all()
    
    # Calculer le nombre de jours restants avant application
    for veille in veilles:
        if veille.date_application:
            days_left = (veille.date_application - datetime.now().date()).days
            veille.days_until_application = days_left
        else:
            veille.days_until_application = None
    
    # Générer rapport - FILTRER LES ACTIONS NON ARCHIVÉES
    actions = ActionConformite.query.filter_by(is_archived=False)\
        .join(VeilleReglementaire).filter(
        VeilleReglementaire.is_active == True,
        VeilleReglementaire.is_archived == False
    ).all()
    
    rapport = generer_rapport_conformite(actions) if 'generer_rapport_conformite' in globals() else {
        'taux_conformite': 0,
        'actions_terminees': 0,
        'actions_en_cours': 0,
        'actions_a_faire': 0,
        'actions_retardees': 0,
        'actions_en_retard': []
    }
    
    # Récupérer tous les utilisateurs pour les assignations
    users = User.query.all()
    
    return render_template('veille/liste.html', 
                         veilles=veilles, 
                         rapport=rapport,
                         users=users,
                         datetime=datetime)

@app.route('/veille/archives')
@login_required
def veille_archives():
    """Afficher les veilles archivées"""
    veilles = VeilleReglementaire.query.filter_by(is_archived=True).all()
    return render_template('veille/archives.html', veilles=veilles,datetime=datetime)

@app.route('/veille/nouvelle', methods=['GET', 'POST'])
@login_required
def nouvelle_veille():
    """Créer une nouvelle veille réglementaire"""
    form = VeilleReglementaireForm()
    recent_veilles = VeilleReglementaire.query.filter_by(is_active=True, is_archived=False)\
        .order_by(VeilleReglementaire.created_at.desc()).limit(5).all()
    
    if form.validate_on_submit():
        veille = VeilleReglementaire(
            titre=form.titre.data,
            description=form.description.data,
            reference=form.reference.data,
            type_reglementation=form.type_reglementation.data,
            organisme_emetteur=form.organisme_emetteur.data,
            date_publication=form.date_publication.data,
            date_application=form.date_application.data,
            statut=form.statut.data,
            impact_estime=form.impact_estime.data,
            created_by=current_user.id,
            is_active=True,
            is_archived=False
        )
        db.session.add(veille)
        db.session.commit()
        flash('Veille réglementaire ajoutée avec succès', 'success')
        return redirect(url_for('veille_reglementaire'))
    
    return render_template('veille/form.html', 
                         form=form, 
                         recent_veilles=recent_veilles,
                         action='create',
                         datetime=datetime)

@app.route('/veille/modifier/<int:id>', methods=['GET', 'POST'])
@login_required
def modifier_veille(id):
    """Modifier une veille existante"""
    veille = VeilleReglementaire.query.get_or_404(id)
    form = VeilleReglementaireForm(obj=veille)
    
    if form.validate_on_submit():
        veille.titre = form.titre.data
        veille.description = form.description.data
        veille.reference = form.reference.data
        veille.type_reglementation = form.type_reglementation.data
        veille.organisme_emetteur = form.organisme_emetteur.data
        veille.date_publication = form.date_publication.data
        veille.date_application = form.date_application.data
        veille.statut = form.statut.data
        veille.impact_estime = form.impact_estime.data
        veille.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash('Veille modifiée avec succès', 'success')
        return redirect(url_for('veille_reglementaire'))
    
    # Récupérer les veilles récentes pour le panneau latéral
    recent_veilles = VeilleReglementaire.query.filter_by(is_active=True, is_archived=False)\
        .filter(VeilleReglementaire.id != id)\
        .order_by(VeilleReglementaire.created_at.desc()).limit(5).all()
    
    return render_template('veille/form.html', 
                         form=form, 
                         veille=veille,
                         recent_veilles=recent_veilles,
                         action='edit',
                         datetime=datetime)

@app.route('/veille/archiver/<int:id>')
@login_required
def archiver_veille(id):
    """Archiver une veille"""
    veille = VeilleReglementaire.query.get_or_404(id)
    veille.is_archived = True
    veille.updated_at = datetime.utcnow()
    db.session.commit()
    flash('Veille archivée avec succès', 'success')
    return redirect(url_for('veille_reglementaire'))

@app.route('/veille/restaurer/<int:id>')
@login_required
def restaurer_veille(id):
    """Restaurer une veille archivée"""
    veille = VeilleReglementaire.query.get_or_404(id)
    veille.is_archived = False
    veille.updated_at = datetime.utcnow()
    db.session.commit()
    flash('Veille restaurée avec succès', 'success')
    return redirect(url_for('veille_archives'))

@app.route('/veille/desactiver/<int:id>')
@login_required
def desactiver_veille(id):
    """Désactiver une veille"""
    veille = VeilleReglementaire.query.get_or_404(id)
    veille.is_active = False
    veille.updated_at = datetime.utcnow()
    db.session.commit()
    flash('Veille désactivée avec succès', 'success')
    return redirect(url_for('veille_reglementaire'))

@app.route('/veille/activer/<int:id>')
@login_required
def activer_veille(id):
    """Activer une veille désactivée"""
    veille = VeilleReglementaire.query.get_or_404(id)
    veille.is_active = True
    veille.updated_at = datetime.utcnow()
    db.session.commit()
    flash('Veille activée avec succès', 'success')
    return redirect(url_for('veille_reglementaire'))

# Dans app.py, après la création de l'app
@app.template_filter('add_days')
def add_days_filter(date, days):
    """Ajouter des jours à une date dans les templates"""
    if not date:
        return None
    return date + timedelta(days=days)

@app.template_filter('days_until')
def days_until_filter(date):
    """Nombre de jours jusqu'à une date"""
    if not date:
        return None
    return (date - datetime.now().date()).days


@app.route('/veille/supprimer/<int:id>')
@login_required
def supprimer_veille(id):
    """Supprimer définitivement une veille (uniquement depuis les archives)"""
    veille = VeilleReglementaire.query.get_or_404(id)
    
    # Vérifier qu'elle est bien archivée
    if not veille.is_archived:
        flash('Impossible de supprimer une veille non archivée', 'error')
        return redirect(url_for('veille_reglementaire'))
    
    # Supprimer d'abord les documents associés
    for doc in veille.documents:
        # Supprimer le fichier physique
        file_path = os.path.join(app.config['UPLOAD_FOLDER_VEILLE'], doc.nom_fichier)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass  # Ignorer si le fichier n'existe pas
        
        # Supprimer l'entrée en base
        db.session.delete(doc)
    
    # Supprimer les actions
    for action in veille.actions:
        db.session.delete(action)
    
    # Supprimer la veille
    db.session.delete(veille)
    db.session.commit()
    
    flash('Veille supprimée définitivement', 'success')
    return redirect(url_for('veille_archives'))

@app.route('/veille/ajouter-action/<int:veille_id>', methods=['POST'])
@login_required
def ajouter_action_conformite(veille_id):
    """Ajouter une action de conformité à une veille"""
    veille = VeilleReglementaire.query.get_or_404(veille_id)
    
    try:
        action = ActionConformite(
            veille_id=veille_id,
            description=request.form['description'],
            responsable_id=int(request.form['responsable_id']),
            date_echeance=datetime.strptime(request.form['date_echeance'], '%Y-%m-%d').date(),
            statut='a_faire',
            is_active=True,        # AJOUTER
            is_archived=False      # AJOUTER
        )
        
        db.session.add(action)
        db.session.commit()
        flash('Action de conformité ajoutée avec succès', 'success')
    except Exception as e:
        flash(f'Erreur lors de l\'ajout de l\'action: {str(e)}', 'error')
    
    return redirect(url_for('veille_reglementaire'))

@app.route('/veille/action/modifier-statut/<int:action_id>', methods=['POST'])
@login_required
def modifier_statut_action(action_id):
    """Modifier le statut d'une action"""
    action = ActionConformite.query.get_or_404(action_id)
    nouveau_statut = request.form['statut']
    
    action.statut = nouveau_statut
    if nouveau_statut == 'termine':
        action.date_accomplissement = datetime.utcnow().date()
    action.updated_at = datetime.utcnow()  # AJOUTER CETTE LIGNE
    
    db.session.commit()
    flash('Statut de l\'action mis à jour', 'success')
    return redirect(request.referrer or url_for('veille_reglementaire'))

@app.route('/veille/ajouter-document/<int:veille_id>', methods=['POST'])
@login_required
def ajouter_document_veille(veille_id):
    """Ajouter un document à une veille"""
    veille = VeilleReglementaire.query.get_or_404(veille_id)
    
    if 'document' not in request.files:
        flash('Aucun fichier sélectionné', 'error')
        return redirect(request.referrer)
    
    file = request.files['document']
    if file.filename == '':
        flash('Aucun fichier sélectionné', 'error')
        return redirect(request.referrer)
    
    if file and allowed_file(file.filename):
        try:
            # Générer un nom de fichier unique
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            unique_filename = f"{timestamp}_{filename}"
            
            # Sauvegarder le fichier
            file_path = os.path.join(app.config['UPLOAD_FOLDER_VEILLE'], unique_filename)
            file.save(file_path)
            
            # Créer l'entrée dans la base de données
            document = VeilleDocument(
                veille_id=veille_id,
                nom_fichier=unique_filename,
                nom_original=filename,
                type_fichier=filename.rsplit('.', 1)[1].lower(),
                taille=os.path.getsize(file_path),
                uploaded_by=current_user.id
            )
            
            db.session.add(document)
            db.session.commit()
            flash('Document ajouté avec succès', 'success')
        except Exception as e:
            flash(f'Erreur lors du téléversement: {str(e)}', 'error')
    else:
        flash('Type de fichier non autorisé', 'error')
    
    return redirect(request.referrer)

@app.route('/veille/telecharger-document/<int:doc_id>')
@login_required
def telecharger_document_veille(doc_id):
    """Télécharger un document"""
    document = VeilleDocument.query.get_or_404(doc_id)
    file_path = os.path.join(app.config['UPLOAD_FOLDER_VEILLE'], document.nom_fichier)
    
    if os.path.exists(file_path):
        return send_file(file_path, 
                        as_attachment=True, 
                        download_name=document.nom_original)
    else:
        flash('Fichier introuvable', 'error')
        return redirect(request.referrer)

@app.route('/veille/supprimer-document/<int:doc_id>')
@login_required
def supprimer_document_veille(doc_id):
    """Supprimer un document"""
    document = VeilleDocument.query.get_or_404(doc_id)
    file_path = os.path.join(app.config['UPLOAD_FOLDER_VEILLE'], document.nom_fichier)
    
    # Supprimer le fichier physique
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError:
            pass  # Ignorer si le fichier n'existe pas
    
    # Supprimer l'entrée en base
    db.session.delete(document)
    db.session.commit()
    
    flash('Document supprimé avec succès', 'success')
    return redirect(request.referrer)

@app.route('/veille/calendrier')
@login_required
def calendrier_veille():
    """Calendrier des échéances"""
    # Récupérer les échéances des 30 prochains jours
    date_debut = datetime.now().date()
    date_fin = date_debut + timedelta(days=30)
    
    actions = ActionConformite.query.filter(
        ActionConformite.date_echeance.between(date_debut, date_fin)
    ).join(VeilleReglementaire).filter(
        VeilleReglementaire.is_active == True
    ).all()
    
    veilles = VeilleReglementaire.query.filter(
        VeilleReglementaire.date_application.between(date_debut, date_fin),
        VeilleReglementaire.is_active == True
    ).all()
    
    return render_template('veille/calendrier.html', 
                         actions=actions, 
                         veilles=veilles,
                         date_debut=date_debut,
                         date_fin=date_fin,
                         datetime=datetime,
                         timedelta=timedelta)

@app.route('/veille/rapport')
@login_required
def rapport_veille():
    """Rapport statistique de la veille"""
    veilles = VeilleReglementaire.query.filter_by(is_active=True).all()
    actions = ActionConformite.query.join(VeilleReglementaire).filter(
        VeilleReglementaire.is_active == True
    ).all()
    
    # Statistiques
    stats = {
        'total_veilles': len(veilles),
        'veilles_en_vigueur': len([v for v in veilles if v.statut == 'en_vigueur']),
        'veilles_projet': len([v for v in veilles if v.statut == 'projet']),
        'veilles_abroge': len([v for v in veilles if v.statut == 'abroge']),
        'actions_total': len(actions),
        'actions_terminees': len([a for a in actions if a.statut == 'termine']),
        'actions_en_cours': len([a for a in actions if a.statut == 'en_cours']),
        'actions_a_faire': len([a for a in actions if a.statut == 'a_faire']),
        'actions_en_retard': len([a for a in actions if a.date_echeance and a.date_echeance < datetime.now().date() and a.statut != 'termine'])
    }
    
    # Distribution par impact
    impacts = {}
    for veille in veilles:
        if veille.impact_estime:
            impacts[veille.impact_estime] = impacts.get(veille.impact_estime, 0) + 1
    
    # Distribution par type
    types = {}
    for veille in veilles:
        if veille.type_reglementation:
            types[veille.type_reglementation] = types.get(veille.type_reglementation, 0) + 1
    
    return render_template('veille/rapport.html', 
                         stats=stats, 
                         impacts=impacts,
                         types=types,
                         veilles=veilles,
                         datetime=datetime,
                         timedelta=timedelta)

@app.route('/veille/action/archiver/<int:action_id>', methods=['POST'])
@login_required
def archiver_action(action_id):
    """Archiver une action"""
    action = ActionConformite.query.get_or_404(action_id)
    action.is_archived = True
    action.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True, 'message': 'Action archivée avec succès'})

@app.route('/veille/action/restaurer/<int:action_id>')
@login_required
def restaurer_action(action_id):
    """Restaurer une action archivée"""
    action = ActionConformite.query.get_or_404(action_id)
    action.is_archived = False
    action.updated_at = datetime.utcnow()
    db.session.commit()
    flash('Action restaurée avec succès', 'success')
    return redirect(request.referrer or url_for('veille_reglementaire'))

@app.route('/veille/action/supprimer/<int:action_id>')
@login_required
def supprimer_action(action_id):
    """Supprimer définitivement une action (uniquement depuis les archives)"""
    action = ActionConformite.query.get_or_404(action_id)
    
    # Vérifier qu'elle est bien archivée
    if not action.is_archived:
        flash('Impossible de supprimer une action non archivée', 'error')
        return redirect(request.referrer or url_for('veille_reglementaire'))
    
    db.session.delete(action)
    db.session.commit()
    
    flash('Action supprimée définitivement', 'success')
    return redirect(request.referrer or url_for('veille_reglementaire'))

@app.route('/veille/action/modifier-responsable/<int:action_id>', methods=['POST'])
@login_required
def modifier_responsable_action(action_id):
    """Modifier le responsable d'une action"""
    action = ActionConformite.query.get_or_404(action_id)
    nouveau_responsable_id = request.form.get('responsable_id')
    
    if nouveau_responsable_id:
        action.responsable_id = int(nouveau_responsable_id)
        action.updated_at = datetime.utcnow()
        db.session.commit()
        flash('Responsable modifié avec succès', 'success')
    
    return redirect(request.referrer or url_for('veille_reglementaire'))


@app.route('/mon-compte/preferences', methods=['GET', 'POST'])
@login_required
def preferences_notifications():
    """Gérer les préférences de notifications de l'utilisateur"""
    form = NotificationPreferencesForm()
    
    # Charger les préférences existantes
    if request.method == 'GET':
        # Exemple: pré-remplir le formulaire avec les préférences existantes
        form.email_nouvelle_constatation.data = True
        form.email_nouvelle_recommandation.data = True
        form.email_nouveau_plan.data = True
        form.email_echeance_7j.data = True
        form.email_retard.data = True
        form.email_validation_requise.data = True
    
    if form.validate_on_submit():
        try:
            # Sauvegarder les préférences dans la base de données
            # À implémenter selon votre modèle de données
            
            flash('Préférences de notifications enregistrées avec succès', 'success')
            return redirect(url_for('profil_utilisateur'))
            
        except Exception as e:
            flash(f'Erreur lors de l\'enregistrement: {str(e)}', 'error')
    
    return render_template('utilisateur/preferences_notifications.html', form=form)


@app.route('/api/notifications/preferences', methods=['GET', 'POST'])
@login_required
def api_preferences_notifications():
    """API pour gérer les préférences de notifications"""
    if request.method == 'GET':
        # Retourner les préférences actuelles
        preferences = {
            'email_nouvelle_constatation': True,
            'email_nouvelle_recommandation': True,
            'email_nouveau_plan': True,
            'email_echeance_7j': True,
            'email_retard': True,
            'email_validation_requise': True
        }
        return jsonify(preferences)
    
    elif request.method == 'POST':
        # Mettre à jour les préférences
        data = request.get_json()
        
        # Sauvegarder les préférences
        # À implémenter selon votre modèle de données
        
        return jsonify({'success': True, 'message': 'Préférences mises à jour'})




@app.route('/commentaire/ajouter', methods=['POST'])
@csrf.exempt
@login_required
def ajouter_commentaire():
    """Ajouter un commentaire"""
    form = CommentaireForm()
    
    if form.validate_on_submit():
        type_entite = form.type_entite.data
        entite_id = form.entite_id.data
        
        commentaire = Commentaire(
            contenu=form.contenu.data,
            type_entite=type_entite,
            entite_id=entite_id,
            utilisateur_id=current_user.id
        )
        
        db.session.add(commentaire)
        db.session.commit()
        
        flash('Commentaire ajouté avec succès', 'success')
    
    # Rediriger vers la page appropriée
    referer = request.referrer or url_for('dashboard')
    return redirect(referer)



@app.route('/veille/action/archives')
@login_required
def archives_actions():
    """Afficher les actions archivées"""
    actions = ActionConformite.query.filter_by(is_archived=True)\
        .order_by(ActionConformite.updated_at.desc()).all()
    return render_template('veille/archives_actions.html', actions=actions, datetime=datetime, timedelta=timedelta)

# ========================
# ROUTES POUR LES RAPPORTS CLICABLES
# ========================

@app.route('/veille/rapport/actions-a-faire')
@login_required
def rapport_actions_a_faire():
    """Afficher toutes les actions à faire"""
    statut = request.args.get('statut', 'a_faire')
    
    # Filtrer par statut et exclure les actions archivées
    actions = ActionConformite.query.filter_by(statut=statut, is_archived=False)\
        .join(VeilleReglementaire).filter(VeilleReglementaire.is_active == True)\
        .order_by(ActionConformite.date_echeance).all()
    
    titre_statut = {
        'a_faire': 'À faire',
        'en_cours': 'En cours',
        'termine': 'Terminées'
    }.get(statut, 'Actions')
    
    return render_template('veille/rapport_actions_a_faire.html', 
                         actions=actions, 
                         titre_statut=titre_statut,
                         statut_selected=statut,
                         datetime=datetime,
                         timedelta=timedelta)


@app.route('/veille/rapport/veilles-en-vigueur')
@login_required
def rapport_veilles_en_vigueur():
    """Afficher toutes les veilles en vigueur"""
    veilles = VeilleReglementaire.query.filter_by(
        statut='en_vigueur', 
        is_active=True, 
        is_archived=False
    ).order_by(VeilleReglementaire.date_application).all()
    
    return render_template('veille/rapport_veilles_en_vigueur.html', 
                         veilles=veilles, 
                         datetime=datetime,
                         timedelta=timedelta)

@app.route('/veille/rapport/veilles-projets')
@login_required
def rapport_veilles_projets():
    """Afficher toutes les veilles en projet"""
    veilles = VeilleReglementaire.query.filter_by(
        statut='projet', 
        is_active=True, 
        is_archived=False
    ).order_by(VeilleReglementaire.created_at.desc()).all()
    
    return render_template('veille/rapport_veilles_projets.html', 
                         veilles=veilles, 
                         datetime=datetime,
                         timedelta=timedelta)

@app.route('/veille/<int:veille_id>')
@login_required
def detail_veille(veille_id):
    """Page détaillée d'une veille"""
    veille = VeilleReglementaire.query.get_or_404(veille_id)
    # Filtrer les actions non archivées pour cette veille
    actions_actives = ActionConformite.query.filter_by(
        veille_id=veille_id, 
        is_archived=False
    ).all()
    
    return render_template('veille/detail_veille.html', 
                         veille=veille, 
                         actions_actives=actions_actives,
                         datetime=datetime,
                         timedelta=timedelta)

# ========================
# FONCTION HELPER POUR RAPPORT - CORRIGÉE
# ========================

def generer_rapport_conformite(actions):
    """Générer un rapport de conformité"""
    # Filtrer uniquement les actions non archivées
    actions_non_archivees = [a for a in actions if not a.is_archived]
    
    actions_terminees = len([a for a in actions_non_archivees if a.statut == 'termine'])
    actions_en_cours = len([a for a in actions_non_archivees if a.statut == 'en_cours'])
    actions_a_faire = len([a for a in actions_non_archivees if a.statut == 'a_faire'])
    
    # Calculer les actions en retard
    actions_retardees = []
    for action in actions_non_archivees:
        if action.date_echeance and action.date_echeance < datetime.now().date() and action.statut != 'termine':
            actions_retardees.append(action)
    
    total_actions = actions_terminees + actions_en_cours + actions_a_faire
    total_actions_for_progress = actions_terminees + actions_en_cours + len(actions_retardees)
    
    # Éviter la division par zéro
    if total_actions > 0:
        taux_conformite = (actions_terminees / total_actions * 100)
    else:
        taux_conformite = 0
    
    # Calculer les actions en retard avec détails
    actions_en_retard_details = []
    for action in actions_retardees:
        jours_retard = (datetime.now().date() - action.date_echeance).days
        actions_en_retard_details.append({
            'action': action,
            'jours_retard': jours_retard
        })
    
    return {
        'taux_conformite': taux_conformite,
        'actions_terminees': actions_terminees,
        'actions_en_cours': actions_en_cours,
        'actions_a_faire': actions_a_faire,
        'actions_retardees': len(actions_retardees),
        'actions_en_retard': actions_en_retard_details,
        'total_actions_for_progress': total_actions_for_progress  # Ajouté
    }

@app.route('/api/evaluation/<int:evaluation_id>/details')
@login_required
def api_details_evaluation(evaluation_id):
    """API pour récupérer les détails d'une évaluation spécifique"""
    evaluation = EvaluationRisque.query.get_or_404(evaluation_id)
    
    return jsonify({
        'success': True,
        'impact_pre': evaluation.impact_pre,
        'probabilite_pre': evaluation.probabilite_pre,
        'niveau_maitrise_pre': evaluation.niveau_maitrise_pre,
        'commentaire_pre_evaluation': evaluation.commentaire_pre_evaluation,
        'impact_val': evaluation.impact_val,
        'probabilite_val': evaluation.probabilite_val,
        'statut_validation': evaluation.statut_validation,
        'commentaire_validation': evaluation.commentaire_validation,
        'impact_conf': evaluation.impact_conf,
        'probabilite_conf': evaluation.probabilite_conf,
        'score_risque': evaluation.score_risque,
        'niveau_risque': evaluation.niveau_risque,
        'date_confirmation': evaluation.date_confirmation.isoformat() if evaluation.date_confirmation else None,
        'url_modification': url_for('evaluer_risque_triphase', id=evaluation.risque_id)
    })
# API pour les données
@app.route('/api/risques/critiques')
@login_required
def api_risques_critiques():
    risques_critiques = []
    for risque in Risque.query.all():
        evaluation = EvaluationRisque.query.filter_by(
            risque_id=risque.id, 
            statut='valide'
        ).order_by(EvaluationRisque.created_at.desc()).first()
        
        if evaluation and evaluation.niveau_risque in ['Élevé', 'Critique']:
            risques_critiques.append({
                'id': risque.id,
                'reference': risque.reference,
                'intitule': risque.intitule,
                'niveau_risque': evaluation.niveau_risque,
                'score': evaluation.score_risque
            })
    
    return jsonify(risques_critiques)

@app.route('/api/kri/evolution/<int:kri_id>')
@login_required
def api_kri_evolution(kri_id):
    kri = KRI.query.get_or_404(kri_id)
    mesures = sorted(kri.mesures, key=lambda x: x.date_mesure)
    
    data = {
        'dates': [m.date_mesure.strftime('%Y-%m-%d') for m in mesures],
        'valeurs': [m.valeur for m in mesures],
        'seuil_alerte': kri.seuil_alerte,
        'seuil_critique': kri.seuil_critique
    }
    
    return jsonify(data)

# Routes pour l'administration


@app.route('/admin/utilisateurs')
@login_required
def liste_utilisateurs():
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    users = User.query.all()
    return render_template('admin/utilisateurs.html', users=users)

@app.route('/admin/utilisateur/creer', methods=['POST'])
@login_required
def creer_utilisateur():
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    username = request.form['username']
    email = request.form['email']
    role = request.form['role']
    department = request.form.get('department')
    password = request.form['password']
    confirm_password = request.form['confirm_password']
    
    if password != confirm_password:
        flash('Les mots de passe ne correspondent pas', 'error')
        return redirect(url_for('liste_utilisateurs'))
    
    if User.query.filter_by(username=username).first():
        flash('Ce nom d\'utilisateur existe déjà', 'error')
        return redirect(url_for('liste_utilisateurs'))
    
    user = User(
        username=username,
        email=email,
        role=role,
        department=department
    )
    user.set_password(password)
    
    db.session.add(user)
    db.session.commit()
    flash('Utilisateur créé avec succès', 'success')
    return redirect(url_for('liste_utilisateurs'))

@app.route('/admin/utilisateur/<int:user_id>/modifier', methods=['POST'])
@login_required
def modifier_utilisateur(user_id):
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    user = User.query.get_or_404(user_id)
    user.username = request.form['username']
    user.email = request.form['email']
    user.role = request.form['role']
    user.department = request.form.get('department')
    user.is_active = 'is_active' in request.form
    
    if request.form['password']:
        user.set_password(request.form['password'])
    
    db.session.commit()
    flash('Utilisateur modifié avec succès', 'success')
    return redirect(url_for('liste_utilisateurs'))

@app.route('/admin/utilisateur/<int:user_id>/toggle', methods=['POST'])
@login_required
def toggle_user(user_id):
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('Vous ne pouvez pas désactiver votre propre compte', 'error')
        return redirect(url_for('liste_utilisateurs'))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = 'activé' if user.is_active else 'désactivé'
    flash(f'Utilisateur {status} avec succès', 'success')
    return redirect(url_for('liste_utilisateurs'))

@app.route('/admin/directions')
@login_required
def admin_directions():
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    directions = Direction.query.all()
    users = User.query.all()
    total_services = Service.query.count()
    total_cartographies = Cartographie.query.count()
    
    return render_template('admin/directions.html', 
                         directions=directions, 
                         users=users,
                         total_services=total_services,
                         total_cartographies=total_cartographies)




@app.route('/export/evaluations-triphase-excel')
@login_required
def export_evaluations_triphase_excel():
    """Export Excel complet des évaluations triphasées"""
    try:
        import pandas as pd
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
        from openpyxl.utils.dataframe import dataframe_to_rows
        import io
        from datetime import datetime
        
        # Créer un workbook
        wb = Workbook()
        
        # Supprimer la feuille par défaut
        wb.remove(wb.active)
        
        # ============================================================================
        # FEUILLE 1 : SYNTHÈSE GÉNÉRALE
        # ============================================================================
        ws_synthese = wb.create_sheet("Synthèse Générale")
        
        # En-tête
        ws_synthese.merge_cells('A1:H1')
        ws_synthese['A1'] = "SYNTHÈSE DES ÉVALUATIONS TRIPHASÉES"
        ws_synthese['A1'].font = Font(size=16, bold=True, color="FFFFFF")
        ws_synthese['A1'].fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        ws_synthese['A1'].alignment = Alignment(horizontal='center', vertical='center')
        
        # Date d'export
        ws_synthese['A2'] = f"Export généré le : {datetime.now().strftime('%d/%m/%Y à %H:%M')}"
        ws_synthese['A2'].font = Font(italic=True)
        
        # Statistiques globales
        headers_synthese = ['Statistique', 'Valeur', 'Détail']
        data_synthese = [
            ['Total des risques évalués', EvaluationRisque.query.count(), 'Toutes phases confondues'],
            ['Évaluations en pré-évaluation', EvaluationRisque.query.filter(EvaluationRisque.date_pre_evaluation.isnot(None)).count(), 'Phase 1'],
            ['Évaluations validées', EvaluationRisque.query.filter(EvaluationRisque.date_validation.isnot(None)).count(), 'Phase 2'],
            ['Évaluations confirmées', EvaluationRisque.query.filter(EvaluationRisque.date_confirmation.isnot(None)).count(), 'Phase 3'],
            ['Risques critiques', EvaluationRisque.query.filter_by(niveau_risque='Critique').count(), 'Score 17-25'],
            ['Risques élevés', EvaluationRisque.query.filter_by(niveau_risque='Élevé').count(), 'Score 11-16'],
            ['Risques moyens', EvaluationRisque.query.filter_by(niveau_risque='Moyen').count(), 'Score 5-10'],
            ['Risques faibles', EvaluationRisque.query.filter_by(niveau_risque='Faible').count(), 'Score 1-4']
        ]
        
        # Ajouter les en-têtes
        for col, header in enumerate(headers_synthese, 1):
            cell = ws_synthese.cell(row=4, column=col)
            cell.value = header
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="34495E", end_color="34495E", fill_type="solid")
            cell.alignment = Alignment(horizontal='center')
        
        # Ajouter les données
        for row, data in enumerate(data_synthese, 5):
            for col, value in enumerate(data, 1):
                cell = ws_synthese.cell(row=row, column=col)
                cell.value = value
                if col == 1:  # Colonne Statistique
                    cell.font = Font(bold=True)
        
        # Ajuster les largeurs de colonnes
        ws_synthese.column_dimensions['A'].width = 30
        ws_synthese.column_dimensions['B'].width = 15
        ws_synthese.column_dimensions['C'].width = 25
        
        # ============================================================================
        # FEUILLE 2 : DÉTAIL DES ÉVALUATIONS
        # ============================================================================
        ws_detail = wb.create_sheet("Détail Évaluations")
        
        # Récupérer toutes les évaluations avec leurs risques
        evaluations = EvaluationRisque.query.join(Risque).all()
        
        # En-têtes détaillés
        headers_detail = [
            'ID Évaluation', 'Référence Risque', 'Intitulé Risque', 'Catégorie',
            'Phase 1 - Impact', 'Phase 1 - Probabilité', 'Phase 1 - Score', 'Phase 1 - Niveau',
            'Phase 2 - Impact', 'Phase 2 - Probabilité', 'Phase 2 - Score', 'Phase 2 - Niveau', 
            'Phase 3 - Impact', 'Phase 3 - Probabilité', 'Phase 3 - Score', 'Phase 3 - Niveau',
            'Score Final', 'Niveau Final', 'Statut', 'Date Pré-éval', 'Date Validation', 'Date Confirmation'
        ]
        
        # Ajouter les en-têtes
        for col, header in enumerate(headers_detail, 1):
            cell = ws_detail.cell(row=1, column=col)
            cell.value = header
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
            cell.alignment = Alignment(horizontal='center')
            cell.border = Border(bottom=Side(style='thin'))
        
        # Couleurs pour les niveaux de risque
        couleur_faible = PatternFill(start_color="27AE60", end_color="27AE60", fill_type="solid")  # Vert
        couleur_moyen = PatternFill(start_color="F39C12", end_color="F39C12", fill_type="solid")   # Orange
        couleur_eleve = PatternFill(start_color="E74C3C", end_color="E74C3C", fill_type="solid")   # Rouge
        couleur_critique = PatternFill(start_color="8B0000", end_color="8B0000", fill_type="solid") # Rouge foncé
        
        # Remplir les données
        for row, eval in enumerate(evaluations, 2):
            # Calculer les scores par phase
            impact_pre = eval.impact_pre or 0
            proba_pre = eval.probabilite_pre or 0
            score_pre = impact_pre * proba_pre
            niveau_pre = calculer_niveau_risque(impact_pre, proba_pre)[0] if impact_pre and proba_pre else "Non évalué"
            
            impact_val = eval.impact_val or impact_pre
            proba_val = eval.probabilite_val or proba_pre
            score_val = impact_val * proba_val
            niveau_val = calculer_niveau_risque(impact_val, proba_val)[0] if impact_val and proba_val else niveau_pre
            
            impact_conf = eval.impact_conf or impact_val
            proba_conf = eval.probabilite_conf or proba_val
            score_conf = impact_conf * proba_conf
            niveau_conf = calculer_niveau_risque(impact_conf, proba_conf)[0] if impact_conf and proba_conf else niveau_val
            
            # Score final (priorité: confirmation > validation > pré-évaluation)
            score_final = score_conf or score_val or score_pre
            niveau_final = niveau_conf or niveau_val or niveau_pre
            
            data_row = [
                eval.id,
                eval.risque.reference,
                eval.risque.intitule,
                eval.risque.categorie,
                impact_pre,
                proba_pre,
                score_pre,
                niveau_pre,
                eval.impact_val if eval.impact_val else impact_pre,
                eval.probabilite_val if eval.probabilite_val else proba_pre,
                score_val,
                niveau_val,
                eval.impact_conf if eval.impact_conf else impact_val,
                eval.probabilite_conf if eval.probabilite_conf else proba_val,
                score_conf,
                niveau_conf,
                score_final,
                niveau_final,
                eval.statut_validation or 'En cours',
                eval.date_pre_evaluation.strftime('%d/%m/%Y') if eval.date_pre_evaluation else '',
                eval.date_validation.strftime('%d/%m/%Y') if eval.date_validation else '',
                eval.date_confirmation.strftime('%d/%m/%Y') if eval.date_confirmation else ''
            ]
            
            # Ajouter la ligne
            for col, value in enumerate(data_row, 1):
                cell = ws_detail.cell(row=row, column=col)
                cell.value = value
                
                # Appliquer les couleurs pour les colonnes de niveau
                if col in [8, 12, 16, 18]:  # Colonnes de niveau
                    if value == 'Faible':
                        cell.fill = couleur_faible
                        cell.font = Font(color="FFFFFF", bold=True)
                    elif value == 'Moyen':
                        cell.fill = couleur_moyen
                        cell.font = Font(color="FFFFFF", bold=True)
                    elif value == 'Élevé':
                        cell.fill = couleur_eleve
                        cell.font = Font(color="FFFFFF", bold=True)
                    elif value == 'Critique':
                        cell.fill = couleur_critique
                        cell.font = Font(color="FFFFFF", bold=True)
                
                # Centrer les scores
                if col in [7, 11, 15, 17]:
                    cell.alignment = Alignment(horizontal='center')
        
        # Ajuster les largeurs de colonnes
        column_widths = [12, 15, 30, 15, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 15, 12, 12, 12]
        for col, width in enumerate(column_widths, 1):
            ws_detail.column_dimensions[chr(64 + col)].width = width
        
        # ============================================================================
        # FEUILLE 3 : MATRICE DES RISQUES
        # ============================================================================
        ws_matrice = wb.create_sheet("Matrice des Risques")
        
        # Créer la matrice 5x5
        ws_matrice.merge_cells('A1:F1')
        ws_matrice['A1'] = "MATRICE DES RISQUES - POSITIONNEMENT"
        ws_matrice['A1'].font = Font(size=14, bold=True, color="FFFFFF")
        ws_matrice['A1'].fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        ws_matrice['A1'].alignment = Alignment(horizontal='center')
        
        # En-têtes des probabilités
        probabilites = ['', '1 - Très rare', '2 - Rare', '3 - Possible', '4 - Probable', '5 - Très probable']
        for col, proba in enumerate(probabilites, 1):
            cell = ws_matrice.cell(row=3, column=col)
            cell.value = proba
            if col > 1:
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal='center')
                cell.fill = PatternFill(start_color="34495E", end_color="34495E", fill_type="solid")
                cell.font = Font(color="FFFFFF")
        
        # Impacts et données de la matrice
        impacts = [
            ('5 - Critique', 5),
            ('4 - Important', 4),
            ('3 - Modéré', 3),
            ('2 - Mineur', 2),
            ('1 - Négligeable', 1)
        ]
        
        for row, (impact_label, impact_val) in enumerate(impacts, 4):
            # Label d'impact
            cell = ws_matrice.cell(row=row, column=1)
            cell.value = impact_label
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='right')
            cell.fill = PatternFill(start_color="34495E", end_color="34495E", fill_type="solid")
            cell.font = Font(color="FFFFFF")
            
            # Cases de la matrice
            for col in range(2, 7):  # Colonnes B à F
                proba_val = col - 1
                score = impact_val * proba_val
                
                cell = ws_matrice.cell(row=row, column=col)
                cell.value = score
                cell.alignment = Alignment(horizontal='center', vertical='center')
                cell.font = Font(bold=True)
                
                # Appliquer la couleur selon le score
                if score <= 4:
                    cell.fill = couleur_faible
                    cell.font = Font(color="FFFFFF", bold=True)
                elif score <= 10:
                    cell.fill = couleur_moyen
                    cell.font = Font(color="FFFFFF", bold=True)
                elif score <= 16:
                    cell.fill = couleur_eleve
                    cell.font = Font(color="FFFFFF", bold=True)
                else:
                    cell.fill = couleur_critique
                    cell.font = Font(color="FFFFFF", bold=True)
        
        # Légende
        ws_matrice['A10'] = "LÉGENDE :"
        ws_matrice['A10'].font = Font(bold=True)
        
        legende_data = [
            ('Faible (1-4)', couleur_faible),
            ('Moyen (5-10)', couleur_moyen),
            ('Élevé (11-16)', couleur_eleve),
            ('Critique (17-25)', couleur_critique)
        ]
        
        for row, (texte, couleur) in enumerate(legende_data, 11):
            cell = ws_matrice.cell(row=row, column=1)
            cell.value = texte
            cell.fill = couleur
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal='center')
        
        # ============================================================================
        # FEUILLE 4 : TABLEAU DE BORDEAUX
        # ============================================================================
        ws_bordeaux = wb.create_sheet("Tableau de Bordeaux")
        
        ws_bordeaux.merge_cells('A1:D1')
        ws_bordeaux['A1'] = "TABLEAU DE BORDEAUX - CLASSEMENT DES RISQUES"
        ws_bordeaux['A1'].font = Font(size=14, bold=True, color="FFFFFF")
        ws_bordeaux['A1'].fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        ws_bordeaux['A1'].alignment = Alignment(horizontal='center')
        
        # Catégories du tableau de Bordeaux
        categories = [
            ('ACTIONS PRIORITAIRES (Critiques)', couleur_critique),
            ('SURVEILLANCE RENFORCÉE (Élevés)', couleur_eleve),
            ('SURVEILLANCE COURANTE (Moyens)', couleur_moyen),
            ('ACTIONS LIMITÉES (Faibles)', couleur_faible)
        ]
        
        row_start = 3
        for cat_index, (categorie, couleur) in enumerate(categories):
            # En-tête de catégorie
            ws_bordeaux.merge_cells(f'A{row_start}:D{row_start}')
            cell = ws_bordeaux.cell(row=row_start, column=1)
            cell.value = categorie
            cell.fill = couleur
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal='center')
            
            # Sous-en-têtes
            headers_bordeaux = ['Référence', 'Intitulé', 'Score', 'Niveau']
            for col, header in enumerate(headers_bordeaux, 1):
                cell = ws_bordeaux.cell(row=row_start + 1, column=col)
                cell.value = header
                cell.font = Font(bold=True)
                cell.fill = PatternFill(start_color="ECF0F1", end_color="ECF0F1", fill_type="solid")
            
            # Récupérer les risques par niveau
            niveau = categorie.split('(')[1].replace(')', '').strip()
            risques_niveau = EvaluationRisque.query.filter_by(niveau_risque=niveau).join(Risque).all()
            
            # Trier par score décroissant
            risques_niveau.sort(key=lambda x: x.score_risque or 0, reverse=True)
            
            # Ajouter les risques
            for risk_index, eval_risk in enumerate(risques_niveau, row_start + 2):
                data_risk = [
                    eval_risk.risque.reference,
                    eval_risk.risque.intitule,
                    eval_risk.score_risque or 0,
                    eval_risk.niveau_risque or 'Non évalué'
                ]
                
                for col, value in enumerate(data_risk, 1):
                    cell = ws_bordeaux.cell(row=risk_index, column=col)
                    cell.value = value
                    
                    # Appliquer la couleur pour la colonne niveau
                    if col == 4:
                        if value == 'Faible':
                            cell.fill = couleur_faible
                            cell.font = Font(color="FFFFFF", bold=True)
                        elif value == 'Moyen':
                            cell.fill = couleur_moyen
                            cell.font = Font(color="FFFFFF", bold=True)
                        elif value == 'Élevé':
                            cell.fill = couleur_eleve
                            cell.font = Font(color="FFFFFF", bold=True)
                        elif value == 'Critique':
                            cell.fill = couleur_critique
                            cell.font = Font(color="FFFFFF", bold=True)
            
            row_start = risk_index + 3
        
        # Ajuster les largeurs
        ws_bordeaux.column_dimensions['A'].width = 15
        ws_bordeaux.column_dimensions['B'].width = 40
        ws_bordeaux.column_dimensions['C'].width = 10
        ws_bordeaux.column_dimensions['D'].width = 12
        
        # ============================================================================
        # SAUVEGARDE ET RETOUR DU FICHIER
        # ============================================================================
        # Sauvegarder dans un buffer
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        
        # Retourner le fichier Excel
        from flask import Response
        return Response(
            buffer.getvalue(),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename=evaluations_triphase_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
            }
        )
        
    except Exception as e:
        flash(f'Erreur lors de l\'export Excel: {str(e)}', 'error')
        return redirect(url_for('dashboard'))
    

@app.route('/admin/direction/nouvelle', methods=['GET', 'POST'])
@login_required
def nouvelle_direction():
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    form = DirectionForm()
    # Utiliser des valeurs numériques pour les choix
    form.responsable_id.choices = [(0, 'Sélectionnez un responsable')] + [(u.id, u.username) for u in User.query.all()]
    
    if form.validate_on_submit():
        # Gérer la valeur 0 comme None
        responsable_id = form.responsable_id.data if form.responsable_id.data and form.responsable_id.data != 0 else None
        
        direction = Direction(
            nom=form.nom.data,
            description=form.description.data,
            responsable_id=responsable_id
        )
        db.session.add(direction)
        db.session.commit()
        flash('Direction créée avec succès', 'success')
        return redirect(url_for('admin_directions'))
    
    return render_template('admin/direction_form.html', form=form)


@app.route('/admin/direction/<int:direction_id>/modifier', methods=['POST'])
@login_required
def modifier_direction(direction_id):
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    direction = Direction.query.get_or_404(direction_id)
    direction.nom = request.form['nom']
    direction.description = request.form['description']
    direction.responsable_id = request.form['responsable_id'] if request.form['responsable_id'] else None
    
    db.session.commit()
    flash('Direction modifiée avec succès', 'success')
    return redirect(url_for('admin_directions'))

@app.route('/admin/service/nouveau/<int:direction_id>', methods=['GET', 'POST'])
@login_required
def nouveau_service(direction_id):
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    direction = Direction.query.get_or_404(direction_id)
    form = ServiceForm()
    form.direction_id.choices = [(d.id, d.nom) for d in Direction.query.all()]
    form.responsable_id.choices = [(0, 'Sélectionnez un responsable')] + [(u.id, u.username) for u in User.query.all()]
    
    # Pré-sélectionner la direction
    form.direction_id.data = direction_id
    
    if form.validate_on_submit():
        # Gérer la valeur 0 comme None
        responsable_id = form.responsable_id.data if form.responsable_id.data and form.responsable_id.data != 0 else None
        
        service = Service(
            nom=form.nom.data,
            description=form.description.data,
            direction_id=form.direction_id.data,
            responsable_id=responsable_id
        )
        db.session.add(service)
        db.session.commit()
        flash('Service créé avec succès', 'success')
        return redirect(url_for('admin_directions'))
    
    return render_template('admin/service_form.html', form=form, direction=direction)

# Routes pour les rapports
@app.route('/rapports')
@login_required
def rapports():
    # Statistiques de base
    total_risques = Risque.query.count()
    total_kri = KRI.query.count()
    total_processus = Processus.query.count()
    
    # Risques par catégorie
    risques_par_categorie = db.session.query(
        Risque.categorie, 
        db.func.count(Risque.id)
    ).group_by(Risque.categorie).all()
    
    # Évaluations récentes
    evaluations_recentes = EvaluationRisque.query.filter(
        EvaluationRisque.created_at >= datetime.now() - timedelta(days=30)
    ).count()
    
    # Top risques critiques
    top_risques = []
    for risque in Risque.query.all():
        derniere_eval = EvaluationRisque.query.filter_by(
            risque_id=risque.id, 
            statut='valide'
        ).order_by(EvaluationRisque.created_at.desc()).first()
        
        if derniere_eval and derniere_eval.niveau_risque in ['Élevé', 'Critique']:
            top_risques.append({
                'reference': risque.reference,
                'intitule': risque.intitule,
                'score': derniere_eval.score_risque,
                'cartographie_nom': risque.cartographie.nom
            })
    
    # Trier par score décroissant et prendre les 5 premiers
    top_risques = sorted(top_risques, key=lambda x: x['score'], reverse=True)[:5]
    
    # Générer matrice consolidée
    toutes_evaluations = EvaluationRisque.query.filter_by(statut='valide').all()
    matrice_consolidee = generer_matrice_risques(toutes_evaluations)
    
    return render_template('rapports/index.html',
                         total_risques=total_risques,
                         total_kri=total_kri,
                         total_processus=total_processus,
                         risques_par_categorie=risques_par_categorie,
                         evaluations_recentes=evaluations_recentes,
                         top_risques=top_risques,
                         matrice_consolidee=matrice_consolidee,
                         stats_directions=[],
                         taux_couverture_kri=65,
                         delai_moyen_evaluation=7,
                         actions_retardees=2,
                         taux_processus_documentes=80)


@app.route('/risque/<int:id>')
@login_required
def detail_risque(id):
    """Page de détail d'un risque avec champs personnalisés"""
    risque = Risque.query.get_or_404(id)
    
    # Vérifier si le risque est archivé
    if risque.is_archived:
        flash('Ce risque est archivé', 'warning')
        return redirect(url_for('risques_archives'))
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            risque.created_by == current_user.id or
            current_user.id in [e.evaluateur_final_id for e in risque.evaluations if e.evaluateur_final_id] or
            current_user.id in [e.validateur_id for e in risque.evaluations if e.validateur_id]):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    # ========== INTÉGRATION DU PARAMÉTRAGE ==========
    
    # 1. Récupérer les champs personnalisés avec leur configuration
    champs_personnalises = []
    for champ in risque.champs_personnalises:
        config = ConfigurationChampRisque.query.filter_by(
            nom_technique=champ.nom_technique
        ).first()
        # Ajouter la configuration comme attribut de l'objet champ
        champ.config = config
        champs_personnalises.append(champ)
    
    # 2. Récupérer les fichiers attachés
    fichiers = FichierRisque.query.filter_by(risque_id=id).order_by(FichierRisque.created_at.desc()).all()
    
    # 3. Champs disponibles pour ajout (pour le modal)
    champs_disponibles = ConfigurationChampRisque.query.filter_by(
        est_actif=True
    ).order_by('section', 'ordre_affichage').all()
    
    # Filtrer ceux qui ne sont pas déjà ajoutés
    champs_deja_ajoutes = [c.nom_technique for c in risque.champs_personnalises]
    champs_disponibles = [c for c in champs_disponibles if c.nom_technique not in champs_deja_ajoutes]
    
    # 4. Configuration fichiers
    config_fichiers = {
        'extensions': list(app.config['ALLOWED_EXTENSIONS']),
        'taille_max_mo': 10,
        'categories': ['document', 'image', 'analyse', 'autre']
    }
    
    # 5. Regrouper les champs par section pour l'affichage
    champs_par_section = {
        'general': [],
        'analyse': [],
        'evaluation': [],
        'documentation': [],
        'personnalise': []
    }
    
    for champ in champs_personnalises:
        if champ.config and champ.config.section in champs_par_section:
            champs_par_section[champ.config.section].append(champ)
        else:
            champs_par_section['personnalise'].append(champ)
    
    # ========== DONNÉES EXISTANTES ==========
    
    # Récupérer TOUTES les évaluations pour l'historique
    toutes_evaluations = EvaluationRisque.query.filter_by(
        risque_id=id
    ).order_by(EvaluationRisque.created_at.desc()).all()
    
    # Filtrer pour n'afficher que les évaluations significatives :
    # - Évaluations complètes (terminées)
    # - La dernière évaluation en cours (si elle existe)
    evaluations_a_afficher = []
    evaluation_en_cours_id = None
    
    # Récupérer l'ID de la dernière évaluation (la plus récente)
    derniere_evaluation = toutes_evaluations[0] if toutes_evaluations else None
    if derniere_evaluation:
        evaluation_en_cours_id = derniere_evaluation.id
    
    for evaluation in toutes_evaluations:
        # Inclure toutes les évaluations terminées (Phase 3)
        if evaluation.date_confirmation:
            evaluations_a_afficher.append(evaluation)
        # Inclure aussi l'évaluation en cours (la plus récente, même si pas terminée)
        elif evaluation.id == evaluation_en_cours_id:
            evaluations_a_afficher.append(evaluation)
        # Inclure les évaluations validées (Phase 2) s'il n'y a pas d'évaluation en cours
        elif evaluation.date_validation and not evaluation.date_confirmation:
            # Vérifier si c'est la plus récente de ce type
            evaluations_validees = [e for e in toutes_evaluations 
                                  if e.date_validation and not e.date_confirmation]
            if evaluations_validees and evaluation.id == evaluations_validees[0].id:
                evaluations_a_afficher.append(evaluation)
    
    # Éliminer les doublons (au cas où)
    evaluations_a_afficher = list({e.id: e for e in evaluations_a_afficher}.values())
    # Trier par date de création décroissante
    evaluations_a_afficher.sort(key=lambda x: x.created_at, reverse=True)
    
    # Récupérer la dernière évaluation pour l'affichage principal
    derniere_evaluation = toutes_evaluations[0] if toutes_evaluations else None
    
    # Variables calculées pour l'affichage de la dernière évaluation
    impact_final = None
    probabilite_final = None
    niveau_maitrise_final = None
    score_final = None
    niveau_risque_final = None
    campagne_info = None
    
    if derniere_evaluation:
        # Calcul des valeurs finales selon la hiérarchie triphasée
        # Utilisation de la méthode get_valeurs_finales() du modèle
        valeurs_finales = derniere_evaluation.get_valeurs_finales()
        
        impact_final = valeurs_finales['impact']
        probabilite_final = valeurs_finales['probabilite']
        niveau_maitrise_final = valeurs_finales['niveau_maitrise']
        score_final = valeurs_finales['score']
        niveau_risque_final = valeurs_finales['niveau_risque']
        
        # Informations de campagne
        campagne_info = {
            'nom': derniere_evaluation.campagne_nom,
            'date_debut': derniere_evaluation.campagne_date_debut,
            'date_fin': derniere_evaluation.campagne_date_fin,
            'objectif': derniere_evaluation.campagne_objectif
        }
    
    # Récupérer les KRI associés s'ils existent (peut être plusieurs)
    kris = KRI.query.filter_by(risque_id=id).order_by(KRI.created_at.desc()).all()
    
    # Récupérer les listes déroulantes pour les catégories et types
    categories_liste = ConfigurationListeDeroulante.query.filter_by(
        nom_technique='categories_risque'
    ).first()
    
    types_risque_liste = ConfigurationListeDeroulante.query.filter_by(
        nom_technique='types_risque'
    ).first()
    
    # ========== CALCULS POUR AFFICHAGE ==========
    
    # Statut de l'évaluation
    statut_evaluation = 'non_evalue'
    if derniere_evaluation:
        if derniere_evaluation.date_confirmation:
            statut_evaluation = 'termine'
        elif derniere_evaluation.date_validation:
            statut_evaluation = 'valide'
        elif derniere_evaluation.date_pre_evaluation:
            statut_evaluation = 'pre_evalue'
    
    # Vérifier si l'utilisateur peut modifier l'évaluation
    peut_modifier_evaluation = False
    if derniere_evaluation:
        peut_modifier_evaluation = (
            current_user.has_permission('can_manage_risks') or
            current_user.id == derniere_evaluation.created_by or
            (derniere_evaluation.referent_pre_evaluation_id and 
             current_user.id == derniere_evaluation.referent_pre_evaluation_id) or
            (derniere_evaluation.validateur_id and 
             current_user.id == derniere_evaluation.validateur_id) or
            (derniere_evaluation.evaluateur_final_id and 
             current_user.id == derniere_evaluation.evaluateur_final_id)
        )
    
    # ========== RENVOI DU TEMPLATE ==========
    
    return render_template('cartographie/risque_detail.html',
                         risque=risque,
                         derniere_evaluation=derniere_evaluation,
                         toutes_evaluations=evaluations_a_afficher,  # Filtrées
                         historique_evaluations=evaluations_a_afficher,  # Pour compatibilité
                         kris=kris,
                         campagne_info=campagne_info,
                         statut_evaluation=statut_evaluation,
                         peut_modifier_evaluation=peut_modifier_evaluation,
                         # Nouvelles données pour le paramétrage
                         champs_personnalises=champs_personnalises,
                         champs_par_section=champs_par_section,
                         fichiers=fichiers,
                         champs_disponibles=champs_disponibles,
                         config_fichiers=config_fichiers,
                         categories_liste=categories_liste,
                         types_risque_liste=types_risque_liste,
                         # Variables calculées pour l'évaluation triphasée
                         impact_final=impact_final,
                         probabilite_final=probabilite_final,
                         niveau_maitrise_final=niveau_maitrise_final,
                         score_final=score_final,
                         niveau_risque_final=niveau_risque_final)

@app.route('/profil/update', methods=['POST'])
@login_required
def update_profil():
    """Mettre à jour le profil utilisateur"""
    user = current_user
    
    # Mettre à jour l'email
    if 'email' in request.form:
        user.email = request.form['email'].strip()
    
    # Mettre à jour le département
    if 'department' in request.form:
        user.department = request.form['department'].strip()
    
    # Mettre à jour le mot de passe si fourni
    new_password = request.form.get('new_password', '').strip()
    confirm_password = request.form.get('confirm_password', '').strip()
    
    if new_password:
        if new_password != confirm_password:
            flash('Les mots de passe ne correspondent pas', 'error')
            return redirect(url_for('profil_utilisateur'))
        
        if len(new_password) < 6:
            flash('Le mot de passe doit contenir au moins 6 caractères', 'error')
            return redirect(url_for('profil_utilisateur'))
        
        user.set_password(new_password)
        flash('Mot de passe mis à jour avec succès', 'success')
    
    try:
        db.session.commit()
        flash('Profil mis à jour avec succès', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la mise à jour: {str(e)}', 'error')
    
    return redirect(url_for('profil_utilisateur'))

@app.route('/profil', methods=['GET', 'POST'])
@app.route('/profil')
@app.route('/mon-profil')
@login_required
def profil_utilisateur():
    """Page de profil - accessible via /profil ou /mon-profil"""
    # Récupérer les données pour les statistiques
    cartographies = Cartographie.query.all()
    kris = KRI.query.all()
    audits = Audit.query.all()
    
    return render_template('utilisateur/profil.html', 
                         user=current_user,
                         cartographies=cartographies,
                         kris=kris,
                         audits=audits)

# Route API pour supprimer un logigramme
@app.route('/api/logigramme/<int:activite_id>', methods=['DELETE'])
@login_required
def api_supprimer_logigramme(activite_id):
    activite = ProcessusActivite.query.get_or_404(activite_id)
    
    # Vérifier que l'utilisateur est le propriétaire
    if activite.created_by != current_user.id:
        return jsonify({'error': 'Non autorisé'}), 403
    
    try:
        db.session.delete(activite)
        db.session.commit()
        return jsonify({'message': 'Logigramme supprimé définitivement'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/logigrammes/archives')
@login_required
def archives_logigrammes():
    """Afficher les logigrammes archivés"""
    try:
        logigrammes_archives = ProcessusActivite.query.filter_by(
            created_by=current_user.id, 
            is_archived=True
        ).options(
            db.joinedload(ProcessusActivite.direction),
            db.joinedload(ProcessusActivite.service)
        ).order_by(ProcessusActivite.archived_at.desc()).all()
        
        return render_template('logigramme/archives_logigrammes.html',
                             logigrammes=logigrammes_archives,
                             directions=Direction.query.all(),
                             services=Service.query.all())
                             
    except Exception as e:
        print(f"Erreur dans archives_logigrammes: {e}")
        return render_template('logigramme/archives_logigrammes.html',
                             logigrammes=[],
                             directions=Direction.query.all(),
                             services=Service.query.all())
    

    
@app.route('/logigramme/nouveau', methods=['GET', 'POST'])
@login_required
def nouveau_logigramme():
    from models import Direction, Service
    
    # Récupérer les directions et services
    directions = Direction.query.order_by(Direction.nom).all()
    services = Service.query.order_by(Service.nom).all()
    
    if request.method == 'POST':
        nom = request.form.get('nom')
        description = request.form.get('description')
        direction_id = request.form.get('direction_id')
        service_id = request.form.get('service_id')
        
        if not nom:
            flash('Le nom est obligatoire', 'error')
            return render_template('logigramme/nouveau_logigramme.html', 
                                 directions=directions, services=services)
        
        nouvelle_activite = ProcessusActivite(
            nom=nom,
            description=description,
            direction_id=direction_id if direction_id else None,
            service_id=service_id if service_id else None,
            created_by=current_user.id
        )
        
        try:
            db.session.add(nouvelle_activite)
            db.session.commit()
            
            flash('Logigramme créé avec succès!', 'success')
            return redirect(url_for('editer_logigramme', id=nouvelle_activite.id))
            
        except Exception as e:
            db.session.rollback()
            flash('Erreur lors de la création: ' + str(e), 'error')
    
    return render_template('logigramme/nouveau_logigramme.html', 
                         directions=directions, services=services)


# Route pour la liste des logigrammes (corriger le nom)
@app.route('/liste_logigrammes')
@login_required
def liste_logigrammes():
    from datetime import datetime
    
    # Logigrammes actifs
    activites_actives = ProcessusActivite.query.filter_by(
        created_by=current_user.id, 
        is_archived=False
    ).options(
        db.joinedload(ProcessusActivite.direction),
        db.joinedload(ProcessusActivite.service),
        db.joinedload(ProcessusActivite.elements),
        db.joinedload(ProcessusActivite.liens)
    ).order_by(ProcessusActivite.created_at.desc()).all()

    # Logigrammes archivés (juste pour le compteur)
    activites_archivees = ProcessusActivite.query.filter_by(
        created_by=current_user.id, 
        is_archived=True
    ).all()

    # Calcul des statistiques
    total_elements = sum(len(activite.elements) for activite in activites_actives)
    total_liens = sum(len(activite.liens) for activite in activites_actives)

    # Directions pour les filtres
    directions = Direction.query.order_by(Direction.nom).all()
    services = Service.query.order_by(Service.nom).all()  # Ajouter cette ligne

    return render_template('logigramme/liste_logigrammes.html', 
                         activites_actives=activites_actives,
                         activites_archivees=activites_archivees,
                         total_elements=total_elements,
                         total_liens=total_liens,
                         directions=directions,
                         services=services,  # Ajouter services
                         now=datetime.now())

@app.route('/api/logigramme/<int:activite_id>', methods=['PUT'])
@csrf.exempt  # <-- AJOUTER CETTE LIGNE
@login_required
def api_modifier_logigramme(activite_id):
    """API pour modifier les informations d'un logigramme"""
    activite = ProcessusActivite.query.get_or_404(activite_id)
    
    # Vérifier que l'utilisateur est le propriétaire
    if activite.created_by != current_user.id:
        return jsonify({'error': 'Non autorisé'}), 403
    
    data = request.get_json()
    
    try:
        # Mettre à jour les champs
        if 'nom' in data:
            activite.nom = data['nom']
        if 'description' in data:
            activite.description = data['description']
        if 'direction_id' in data:
            activite.direction_id = data['direction_id'] if data['direction_id'] else None
        if 'service_id' in data:
            activite.service_id = data['service_id'] if data['service_id'] else None
        
        activite.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Logigramme modifié avec succès',
            'logigramme': {
                'id': activite.id,
                'nom': activite.nom,
                'description': activite.description,
                'direction_id': activite.direction_id,
                'service_id': activite.service_id
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Erreur modification logigramme: {e}")
        return jsonify({
            'success': False,
            'message': 'Erreur lors de la modification du logigramme: ' + str(e)
        }), 500

@app.route('/parametrage/listes')
@login_required
def parametrage_listes():
    """Page de paramétrage des listes déroulantes"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    listes = ConfigurationListeDeroulante.query.order_by('nom_affichage').all()
    liste_form = ConfigurationListeForm()
    
    return render_template('admin/parametrage/parametrage_listes.html',
                         listes=listes,
                         liste_form=liste_form)



@app.route('/parametrage/champs')
@login_required
def parametrage_champs():
    """Page de paramétrage des champs personnalisés"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    # Récupérer tous les champs configurés
    champs = ConfigurationChampRisque.query.order_by('section', 'ordre_affichage').all()
    
    # Regrouper par section pour l'affichage
    champs_par_section = {
        'general': [],
        'analyse': [],
        'evaluation': [],
        'documentation': [],
        'personnalise': []
    }
    
    for champ in champs:
        if champ.section in champs_par_section:
            champs_par_section[champ.section].append(champ)
        else:
            champs_par_section['personnalise'].append(champ)
    
    # Formulaire pour ajouter un champ
    form = ConfigurationChampForm()
    
    return render_template('admin/parametrage/parametrage_champs.html',
                         champs=champs,
                         champs_par_section=champs_par_section,
                         form=form)


@app.route('/parametrage/fichiers')
@login_required
def parametrage_fichiers():
    """Page de paramétrage des fichiers"""
    if not current_user.has_permission('can_manage_settings'):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    config_fichiers = get_config_fichiers()  # Utilisez la fonction
    
    return render_template('admin/parametrage/parametrage_fichiers.html',
                         config_fichiers=config_fichiers)

@app.route('/api/logigramme/<int:activite_id>/archiver', methods=['POST'])
@csrf.exempt  # <-- AJOUTER CETTE LIGNE
@login_required
def api_archiver_logigramme(activite_id):
    activite = ProcessusActivite.query.get_or_404(activite_id)
    
    # Vérifier que l'utilisateur est le propriétaire
    if activite.created_by != current_user.id:
        return jsonify({'error': 'Non autorisé'}), 403
    
    try:
        activite.is_archived = True
        activite.archived_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'message': 'Logigramme archivé avec succès'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/logigramme/<int:activite_id>/dupliquer', methods=['POST'])
@csrf.exempt  # <-- AJOUTER CETTE LIGNE
@login_required
def api_dupliquer_logigramme(activite_id):
    activite = ProcessusActivite.query.get_or_404(activite_id)
    
    # Vérifier que l'utilisateur est le propriétaire
    if activite.created_by != current_user.id:
        return jsonify({'error': 'Non autorisé'}), 403
    
    data = request.get_json()
    nom_copie = data.get('nom') if data else f"{activite.nom} (Copie)"
    
    try:
        # Créer une copie du logigramme
        nouvelle_activite = ProcessusActivite(
            nom=nom_copie,
            description=activite.description,
            direction_id=activite.direction_id,
            service_id=activite.service_id,
            created_by=current_user.id
        )
        db.session.add(nouvelle_activite)
        db.session.flush()  # Pour obtenir l'ID
        
        # Copier les éléments
        for element in activite.elements:
            nouvel_element = ElementLogigramme(
                activite_id=nouvelle_activite.id,
                type_element=element.type_element,
                libelle=element.libelle,
                description=element.description,
                position_x=element.position_x,
                position_y=element.position_y,
                style=element.style
            )
            db.session.add(nouvel_element)
        
        db.session.commit()
        return jsonify({'message': 'Logigramme dupliqué avec succès', 'id': nouvelle_activite.id})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/logigramme/<int:activite_id>/restaurer', methods=['POST'])
@login_required
def api_restaurer_logigramme(activite_id):
    activite = ProcessusActivite.query.get_or_404(activite_id)
    
    # Vérifier que l'utilisateur est le propriétaire
    if activite.created_by != current_user.id:
        return jsonify({'error': 'Non autorisé'}), 403
    
    try:
        activite.restaurer()
        db.session.commit()
        return jsonify({'message': 'Logigramme restauré avec succès'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    

@app.route('/editer_logigramme/<int:id>')
@login_required
def editer_logigramme(id):
    activite = ProcessusActivite.query.filter_by(
        id=id, 
        created_by=current_user.id,
        is_archived=False
    ).first_or_404()
    
    return render_template('logigramme/editeur_logigramme.html', activite=activite)


# === API POUR LOGIGRAMME ===

# Dans app.py, modifiez toutes les routes API comme ceci :

@app.route('/api/logigramme/<int:activite_id>/elements', methods=['GET', 'POST'])
@csrf.exempt  # <-- AJOUTER
@login_required
def api_elements_logigramme(activite_id):
    if request.method == 'GET':
        elements = ElementLogigramme.query.filter_by(activite_id=activite_id).all()
        return jsonify([{
            'id': el.id,
            'type': el.type_element,
            'libelle': el.libelle,
            'description': el.description,
            'position_x': el.position_x,
            'position_y': el.position_y,
            'style': el.style or {}
        } for el in elements])
    
    elif request.method == 'POST':
        # Vérifier le token CSRF pour les requêtes POST
        if not validate_csrf():
            return jsonify({'error': 'Token CSRF invalide'}), 400
            
        data = request.get_json()
        nouvel_element = ElementLogigramme(
            activite_id=activite_id,
            type_element=data['type'],
            libelle=data['libelle'],
            description=data.get('description', ''),
            position_x=data['position_x'],
            position_y=data['position_y'],
            style=data.get('style', {})
        )
        db.session.add(nouvel_element)
        db.session.commit()
        return jsonify({'id': nouvel_element.id, 'message': 'Élément créé'})

def validate_csrf():
    """Valide le token CSRF pour les requêtes AJAX"""
    try:
        csrf.protect()
        return True
    except:
        return False

@app.route('/api/element/<int:element_id>', methods=['PUT', 'DELETE'])
@csrf.exempt
@login_required
def api_element_logigramme(element_id):
    element = ElementLogigramme.query.get_or_404(element_id)
    
    if request.method == 'PUT':
        data = request.get_json()
        element.libelle = data.get('libelle', element.libelle)
        element.description = data.get('description', element.description)
        element.position_x = data.get('position_x', element.position_x)
        element.position_y = data.get('position_y', element.position_y)
        element.style = data.get('style', element.style)
        db.session.commit()
        return jsonify({'message': 'Élément mis à jour'})
    
    elif request.method == 'DELETE':
        db.session.delete(element)
        db.session.commit()
        return jsonify({'message': 'Élément supprimé'})

@app.route('/api/logigramme/<int:activite_id>/liens', methods=['GET', 'POST'])
@csrf.exempt
@login_required
def api_liens_logigramme(activite_id):
    if request.method == 'GET':
        liens = LienLogigramme.query.filter_by(activite_id=activite_id).all()
        return jsonify([{
            'id': lien.id,
            'source_id': lien.element_source_id,
            'cible_id': lien.element_cible_id,
            'libelle': lien.libelle,
            'style': lien.style or {}
        } for lien in liens])
    
    elif request.method == 'POST':
        data = request.get_json()
        nouveau_lien = LienLogigramme(
            activite_id=activite_id,
            element_source_id=data['source_id'],
            element_cible_id=data['cible_id'],
            libelle=data.get('libelle', ''),
            style=data.get('style', {})
        )
        db.session.add(nouveau_lien)
        db.session.commit()
        return jsonify({'id': nouveau_lien.id, 'message': 'Lien créé'})

@app.route('/api/lien/<int:lien_id>', methods=['DELETE'])
@csrf.exempt
@login_required
def api_lien_logigramme(lien_id):
    lien = LienLogigramme.query.get_or_404(lien_id)
    db.session.delete(lien)
    db.session.commit()
    return jsonify({'message': 'Lien supprimé'})



# Route de test
@app.route('/api/test/organigramme')
@login_required
def test_organigramme():
    return jsonify({
        'success': True,
        'message': 'API Organigramme fonctionnelle',
        'timestamp': datetime.utcnow().isoformat()
    })


@app.route('/risque/<int:id>/modifier', methods=['GET', 'POST'])
@login_required
def modifier_risque(id):
    """Modifier un risque existant"""
    risque = Risque.query.get_or_404(id)
    
    # Vérifier les permissions
    if not (current_user.has_permission('can_manage_risks') or 
            risque.created_by == current_user.id):
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    form = RisqueForm(obj=risque)
    
    # Récupérer les configurations de listes déroulantes
    categories_liste = ConfigurationListeDeroulante.query.filter_by(
        nom_technique='categorie'
    ).first()
    
    types_risque_liste = ConfigurationListeDeroulante.query.filter_by(
        nom_technique='type_risque'
    ).first()
    
    # Récupérer les champs configurés
    champs_configures = ConfigurationChampRisque.query.filter_by(
        est_actif=True
    ).order_by('section', 'ordre_affichage').all()
    
    # Récupérer les valeurs existantes des champs personnalisés
    valeurs_existantes = {}
    for champ in risque.champs_personnalises:
        valeurs_existantes[champ.nom_technique] = champ.get_valeur()
    
    # Configuration fichiers pour le template
    config_fichiers = {
        'extensions': list(app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'png', 'txt'})),
        'taille_max_mo': app.config.get('MAX_CONTENT_LENGTH', 10 * 1024 * 1024) // (1024 * 1024),
        'categories': ['document', 'image', 'analyse', 'autre']
    }
    
    if form.validate_on_submit():
        # Mettre à jour les champs de base
        risque.intitule = form.intitule.data
        risque.description = form.description.data
        risque.processus_concerne = form.processus_concerne.data
        
        # Mettre à jour les listes déroulantes
        if categories_liste:
            risque.categorie = request.form.get('categorie', '')
        else:
            risque.categorie = form.categorie.data
            
        if types_risque_liste:
            risque.type_risque = request.form.get('type_risque', '')
        else:
            risque.type_risque = form.type_risque.data
            
        risque.cause_racine = form.cause_racine.data
        risque.consequences = form.consequences.data
        
        # Gérer les champs personnalisés
        for champ in champs_configures:
            field_name = f'champ_{champ.nom_technique}'
            fichier_name = f'fichier_{champ.nom_technique}'
            
            if champ.type_champ == 'fichier':
                # Gestion des fichiers
                if fichier_name in request.files:
                    fichier = request.files[fichier_name]
                    if fichier and fichier.filename:
                        # Supprimer l'ancien fichier si demandé
                        if request.form.get(f'supprimer_fichier_{champ.nom_technique}') == 'true':
                            ancien_champ = ChampPersonnaliseRisque.query.filter_by(
                                risque_id=risque.id,
                                nom_technique=champ.nom_technique
                            ).first()
                            if ancien_champ and ancien_champ.get_valeur():
                                # Supprimer le fichier physique
                                chemin_fichier = os.path.join(
                                    app.config['UPLOAD_FOLDER'], 
                                    'risques', 
                                    str(risque.id), 
                                    ancien_champ.get_valeur()
                                )
                                if os.path.exists(chemin_fichier):
                                    os.remove(chemin_fichier)
                            
                            # Supprimer l'enregistrement
                            if ancien_champ:
                                db.session.delete(ancien_champ)
                        
                        # Sauvegarder le nouveau fichier
                        nom_fichier = secure_filename(fichier.filename)
                        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                        nom_unique = f"{timestamp}_{nom_fichier}"
                        
                        dossier = os.path.join(app.config['UPLOAD_FOLDER'], 'risques', str(risque.id))
                        os.makedirs(dossier, exist_ok=True)
                        chemin = os.path.join(dossier, nom_unique)
                        
                        fichier.save(chemin)
                        
                        # Créer ou mettre à jour le champ
                        champ_perso = ChampPersonnaliseRisque.query.filter_by(
                            risque_id=risque.id,
                            nom_technique=champ.nom_technique
                        ).first()
                        
                        if not champ_perso:
                            champ_perso = ChampPersonnaliseRisque(
                                risque_id=risque.id,
                                nom_technique=champ.nom_technique
                            )
                        
                        champ_perso.set_valeur(nom_fichier)
                        db.session.add(champ_perso)
            else:
                # Gestion des autres types de champs
                if field_name in request.form:
                    valeur = request.form[field_name]
                    
                    # Pour les checkbox, valeur peut être "true" ou absente
                    if champ.type_champ == 'checkbox':
                        valeur = valeur == 'true'
                    
                    # Pour les multiselect, récupérer toutes les valeurs
                    elif champ.type_champ == 'multiselect':
                        valeurs = request.form.getlist(field_name)
                        valeur = valeurs
                    
                    champ_perso = ChampPersonnaliseRisque.query.filter_by(
                        risque_id=risque.id,
                        nom_technique=champ.nom_technique
                    ).first()
                    
                    if not champ_perso and valeur:
                        # Créer un nouveau champ seulement si valeur non vide
                        champ_perso = ChampPersonnaliseRisque(
                            risque_id=risque.id,
                            nom_technique=champ.nom_technique
                        )
                        champ_perso.set_valeur(valeur)
                        db.session.add(champ_perso)
                    elif champ_perso:
                        if valeur or (champ.est_obligatoire and valeur != ''):
                            champ_perso.set_valeur(valeur)
                            db.session.add(champ_perso)
                        else:
                            # Supprimer le champ si vide et non obligatoire
                            db.session.delete(champ_perso)
        
        # Gérer les fichiers additionnels
        for i in range(10):  # Limite de 10 fichiers additionnels
            fichier_key = f'fichier_additionnel_{i}'
            categorie_key = f'categorie_fichier_{i}'
            description_key = f'description_fichier_{i}'
            
            if fichier_key in request.files:
                fichier = request.files[fichier_key]
                if fichier and fichier.filename:
                    # Sauvegarder le fichier
                    nom_fichier = secure_filename(fichier.filename)
                    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                    nom_unique = f"{timestamp}_{nom_fichier}"
                    
                    dossier = os.path.join(app.config['UPLOAD_FOLDER'], 'risques', str(risque.id))
                    os.makedirs(dossier, exist_ok=True)
                    chemin = os.path.join(dossier, nom_unique)
                    
                    fichier.save(chemin)
                    
                    # Enregistrer en base
                    fichier_db = FichierRisque(
                        risque_id=risque.id,
                        nom_fichier=nom_fichier,
                        chemin_fichier=chemin,
                        type_fichier=fichier.content_type,
                        taille=os.path.getsize(chemin),
                        categorie=request.form.get(categorie_key, 'document'),
                        description=request.form.get(description_key, ''),
                        uploaded_by=current_user.id
                    )
                    db.session.add(fichier_db)
        
        db.session.commit()
        
        # 🔥 SYNCHRONISATION AUTOMATIQUE
        declencher_mise_a_jour_risque(risque.id, 'modification', current_user.id)
        synchroniser_matrices_apres_modification(risque.cartographie_id)
        
        flash('Risque modifié avec succès', 'success')
        return redirect(url_for('detail_risque', id=risque.id))
    
    return render_template('cartographie/risque_form.html',
                         form=form,
                         risque=risque,
                         action='modifier',
                         categories_liste=categories_liste,
                         types_risque_liste=types_risque_liste,
                         champs_configures=champs_configures,
                         valeurs_existantes=valeurs_existantes,
                         config_fichiers=config_fichiers)

# Ajouter après les routes existantes dans app.py

@app.route('/processus/<int:id>/organigramme-avance')
@login_required
def organigramme_avance(id):
    """Page d'organigramme avancé avec fonctionnalités étendues"""
    processus = Processus.query.get_or_404(id)
    etapes = EtapeProcessus.query.filter_by(processus_id=id).order_by(EtapeProcessus.ordre).all()
    liens = LienProcessus.query.filter_by(processus_id=id).all()
    zones_risque = ZoneRisqueOrganigramme.query.filter_by(processus_id=id).all()
    users = User.query.all()
    
    return render_template('processus/organigramme_avance.html',
                         processus=processus,
                         etapes=etapes,
                         liens=liens,
                         zones_risque=zones_risque,
                         users=users)

# Routes pour la gestion des liens
@app.route('/processus/<int:processus_id>/lien/ajouter', methods=['POST'])
@login_required
def ajouter_lien_processus(processus_id):
    """Ajouter un lien entre deux étapes"""
    processus = Processus.query.get_or_404(processus_id)
    
    lien = LienProcessus(
        processus_id=processus_id,
        etape_source_id=request.form['etape_source_id'],
        etape_cible_id=request.form['etape_cible_id'],
        type_lien=request.form['type_lien'],
        direction=request.form.get('direction', 'bas'),
        position_x=request.form.get('position_x', 0),
        position_y=request.form.get('position_y', 0)
    )
    
    db.session.add(lien)
    db.session.commit()
    
    flash('Lien ajouté avec succès', 'success')
    return redirect(url_for('organigramme_avance', id=processus_id))

@app.route('/lien/<int:id>/modifier', methods=['POST'])
@login_required
def modifier_lien_processus(id):
    """Modifier un lien existant"""
    lien = LienProcessus.query.get_or_404(id)
    
    lien.type_lien = request.form['type_lien']
    lien.direction = request.form['direction']
    lien.position_x = request.form.get('position_x', 0)
    lien.position_y = request.form.get('position_y', 0)
    
    db.session.commit()
    flash('Lien modifié avec succès', 'success')
    return redirect(url_for('organigramme_avance', id=lien.processus_id))

@app.route('/lien/<int:id>/supprimer', methods=['POST'])
@login_required
def supprimer_lien_processus(id):
    """Supprimer un lien"""
    lien = LienProcessus.query.get_or_404(id)
    processus_id = lien.processus_id
    
    db.session.delete(lien)
    db.session.commit()
    flash('Lien supprimé avec succès', 'success')
    return redirect(url_for('organigramme_avance', id=processus_id))


@app.route('/zone-risque-organigramme/<int:id>/modifier', methods=['POST'])
@login_required
def modifier_zone_risque_organigramme(id):
    """Modifier une zone de risque sur l'organigramme"""
    zone_risque = ZoneRisqueOrganigramme.query.get_or_404(id)
    
    zone_risque.nom = request.form['nom']
    zone_risque.description = request.form.get('description')
    zone_risque.type_risque = request.form['type_risque']
    zone_risque.niveau_risque = request.form['niveau_risque']
    zone_risque.position_x = request.form['position_x']
    zone_risque.position_y = request.form['position_y']
    zone_risque.largeur = request.form.get('largeur', 200)
    zone_risque.hauteur = request.form.get('hauteur', 100)
    zone_risque.etapes_associees = request.form.get('etapes_associees', '')
    
    db.session.commit()
    flash('Zone de risque modifiée avec succès', 'success')
    return redirect(url_for('organigramme_avance', id=zone_risque.processus_id))

@app.route('/zone-risque-organigramme/<int:id>/supprimer', methods=['POST'])
@login_required
def supprimer_zone_risque_organigramme(id):
    """Supprimer une zone de risque de l'organigramme"""
    zone_risque = ZoneRisqueOrganigramme.query.get_or_404(id)
    processus_id = zone_risque.processus_id
    
    db.session.delete(zone_risque)
    db.session.commit()
    flash('Zone de risque supprimée avec succès', 'success')
    return redirect(url_for('organigramme_avance', id=processus_id))

# API pour les données de l'organigramme
@app.route('/api/processus/<int:processus_id>/organigramme-data')
@login_required
def api_organigramme_data(processus_id):
    """API pour récupérer les données de l'organigramme (ancienne version)"""
    processus = Processus.query.get_or_404(processus_id)
    etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).order_by(EtapeProcessus.ordre).all()
    liens = LienProcessus.query.filter_by(processus_id=processus_id).all()
    zones_risque = ZoneRisqueOrganigramme.query.filter_by(processus_id=processus_id).all()
    
    return jsonify({
        'processus': {'id': processus.id, 'nom': processus.nom, 'description': processus.description},
        'etapes': [{
            'id': e.id, 'ordre': e.ordre, 'nom': e.nom, 'description': e.description,
            'responsable': e.responsable.username if e.responsable else None,
            'duree_estimee': e.duree_estimee,
            'position_x': e.position_x or e.ordre * 300,
            'position_y': e.position_y or 100
        } for e in etapes],
        'liens': [{
            'id': l.id,
            'etape_source_id': l.etape_source_id,
            'etape_cible_id': l.etape_cible_id,
            'type_lien': l.type_lien,
            'label': getattr(l, 'label', '')  # <-- utiliser label ou empty string
        } for l in liens],
        'zones_risque': [{
            'id': z.id,
            'nom': z.nom,
            'description': z.description,
            'niveau_risque': z.niveau_risque,
            'couleur': z.couleur,
            'etapes_associees': [int(x) for x in z.etapes_associees.split(',')] if z.etapes_associees else []
        } for z in zones_risque]
    })


# Routes API pour l'organigramme fluide
@app.route('/api/processus/<int:processus_id>/etapes', methods=['GET'])
def api_get_etapes_processus(processus_id):
    """Récupérer toutes les étapes d'un processus"""
    try:
        processus = Processus.query.get_or_404(processus_id)
        etapes = Etape.query.filter_by(processus_id=processus_id).all()
        
        return jsonify([{
            'id': etape.id,
            'nom': etape.nom,
            'type_etape': etape.type_etape,
            'description': etape.description,
            'position_x': etape.position_x,
            'position_y': etape.position_y,
            'couleur': etape.couleur,
            'responsable': etape.responsable.username if etape.responsable else None,
            'responsable_id': etape.responsable_id,
            'ordre': etape.ordre
        } for etape in etapes])
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/liens')
@login_required
def api_get_liens_processus(processus_id):
    """Récupérer tous les liens d'un processus"""
    try:
        liens = LienProcessus.query.filter_by(processus_id=processus_id).all()
        
        return jsonify({
            'success': True,
            'liens': [{
                'id': l.id,
                'source': l.etape_source_id,
                'cible': l.etape_cible_id,
                'type': l.type_lien or 'sequence',
                'label': l.label or ''
            } for l in liens]
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500



@app.route('/api/etape/<int:etape_id>/position', methods=['PUT'])
@login_required
def api_update_etape_position(etape_id):
    """Mettre à jour uniquement la position d'une étape"""
    try:
        etape = EtapeProcessus.query.get_or_404(etape_id)
        data = request.get_json()
        
        print(f"📍 Mise à jour position étape {etape_id}:", data)
        
        # Mettre à jour les positions
        if 'position_x' in data:
            etape.position_x = data['position_x']
        if 'position_y' in data:
            etape.position_y = data['position_y']
        
        etape.updated_at = datetime.utcnow()
        db.session.commit()
        
        # Synchronisation automatique
        synchroniser_organigramme_complet(etape.processus_id)
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur mise à jour position: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/elements-organisation', methods=['GET'])
@login_required
def api_elements_organisation(processus_id):
    """API pour les éléments d'organisation (lignes, titres)"""
    try:
        # Pour l'instant, retourner des données vides
        return jsonify({
            'lignes': [],
            'titres': [],
            'zones_risque': []
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/etapes/<int:etape_id>', methods=['DELETE'])
def api_delete_etape(etape_id):
    """Supprimer une étape"""
    try:
        etape = Etape.query.get_or_404(etape_id)
        
        # Supprimer les liens associés
        Lien.query.filter(
            (Lien.etape_source_id == etape_id) | (Lien.etape_cible_id == etape_id)
        ).delete()
        
        db.session.delete(etape)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/risque/<int:id>/nouvelle-evaluation', methods=['POST'])
@login_required
def demarrer_nouvelle_evaluation(id):
    """Démarrer une nouvelle évaluation pour un risque"""
    risque = Risque.query.get_or_404(id)
    
    try:
        # Vérifier s'il y a une évaluation en cours
        evaluation_en_cours = EvaluationRisque.query.filter_by(
            risque_id=id, 
            statut_validation='en_attente'
        ).first()
        
        if evaluation_en_cours:
            flash('❌ Une évaluation est déjà en cours pour ce risque', 'error')
            return redirect(url_for('detail_risque', id=id))
        
        # Créer une nouvelle évaluation avec référence unique
        derniere_eval = EvaluationRisque.query.filter_by(risque_id=id).order_by(EvaluationRisque.created_at.desc()).first()
        numero_evaluation = (derniere_eval.id + 1) if derniere_eval else 1
        
        nouvelle_evaluation = EvaluationRisque(
            risque_id=id,
            type_evaluation=f'evaluation_{numero_evaluation}',
            statut_validation='en_attente',
            created_by=current_user.id
        )
        
        db.session.add(nouvelle_evaluation)
        db.session.commit()
        
        # 🔄 SYNCHRONISATION AUTOMATIQUE
        synchroniser_evaluation_triphase(id)
        
        flash('🆕 Nouvelle évaluation démarrée avec succès', 'success')
        return redirect(url_for('evaluer_risque_triphase', id=id))
        
    except Exception as e:
        db.session.rollback()
        flash(f'❌ Erreur lors du démarrage: {str(e)}', 'error')
        return redirect(url_for('detail_risque', id=id))



@app.route('/api/processus/<int:processus_id>/organigramme/sauvegarder', methods=['POST'])
def api_sauvegarder_organigramme(processus_id):
    """Sauvegarder l'ensemble de l'organigramme"""
    try:
        data = request.get_json()
        
        # Sauvegarder les positions des étapes
        for etape_data in data.get('etapes', []):
            etape = Etape.query.get(etape_data['id'])
            if etape and etape.processus_id == processus_id:
                etape.position_x = etape_data.get('x', etape.position_x)
                etape.position_y = etape_data.get('y', etape.position_y)
        
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# Route pour dupliquer une étape avec ses liens
@app.route('/etape/<int:etape_id>/dupliquer', methods=['POST'])
@login_required
def dupliquer_etape_organigramme(etape_id):
    """Dupliquer une étape dans l'organigramme"""
    etape_originale = EtapeProcessus.query.get_or_404(etape_id)
    
    # Créer une nouvelle étape
    nouvelle_etape = EtapeProcessus(
        processus_id=etape_originale.processus_id,
        ordre=etape_originale.ordre + 0.5,  # Position intermédiaire
        nom=f"{etape_originale.nom} (Copie)",
        description=etape_originale.description,
        responsable_id=etape_originale.responsable_id,
        duree_estimee=etape_originale.duree_estimee,
        inputs=etape_originale.inputs,
        outputs=etape_originale.outputs,
        position_x=getattr(etape_originale, 'position_x', 0) + 50,
        position_y=getattr(etape_originale, 'position_y', 0) + 50
    )
    
    db.session.add(nouvelle_etape)
    db.session.flush()  # Pour obtenir l'ID
    
    # Dupliquer les sous-étapes
    for sous_etape in etape_originale.sous_etapes:
        nouvelle_sous_etape = SousEtapeProcessus(
            etape_id=nouvelle_etape.id,
            ordre=sous_etape.ordre,
            nom=sous_etape.nom,
            description=sous_etape.description,
            responsable_id=sous_etape.responsable_id,
            duree_estimee=sous_etape.duree_estimee,
            inputs=sous_etape.inputs,
            outputs=sous_etape.outputs
        )
        db.session.add(nouvelle_sous_etape)
    
    db.session.commit()
    
    flash('Étape dupliquée avec succès', 'success')
    return redirect(url_for('organigramme_avance', id=etape_originale.processus_id))

@app.route('/risque/<int:id>/evaluation/rapide', methods=['POST'])
@login_required
def evaluation_rapide_risque(id):
    """Évaluation rapide d'un risque depuis la liste"""
    risque = Risque.query.get_or_404(id)
    
    impact = int(request.form.get('impact', 0))
    probabilite = int(request.form.get('probabilite', 0))
    commentaire = request.form.get('commentaire', '')
    
    if impact == 0 or probabilite == 0:
        flash('Veuillez sélectionner un niveau d\'impact et de probabilité', 'error')
        return redirect(url_for('detail_cartographie', id=risque.cartographie_id))
    
    # Calculer le score et le niveau de risque
    score_risque = impact * probabilite
    niveau_risque, couleur = calculer_niveau_risque(impact, probabilite)
    
    # Créer l'évaluation
    evaluation = EvaluationRisque(
        risque_id=id,
        type_evaluation='rapide',
        evaluateur_id=current_user.id,
        impact=impact,
        probabilite=probabilite,
        niveau_maitrise=3,  # Valeur par défaut
        commentaire=commentaire,
        score_risque=score_risque,
        niveau_risque=niveau_risque,
        statut='valide'  # Les évaluations rapides sont automatiquement validées
    )
    
    db.session.add(evaluation)
    db.session.commit()
    
    flash(f'Risque {risque.reference} évalué avec succès - Niveau: {niveau_risque}', 'success')
    return redirect(url_for('detail_cartographie', id=risque.cartographie_id))

# Ajouter après les routes existantes

# Route principale organigramme fluide
@app.route('/processus/<int:id>/organigramme-fluide')
@login_required
def organigramme_fluide(id):
    """Organigramme simplifié et fluide"""
    processus = Processus.query.get_or_404(id)
    etapes = EtapeProcessus.query.filter_by(processus_id=id).order_by(EtapeProcessus.ordre).all()
    return render_template('processus/organigramme_fluide.html',
                         processus=processus,
                         etapes=etapes)


# Dans app.py, ajoutez ces routes

@app.route('/processus/<int:id>/synchroniser-organigramme', methods=['POST'])
@login_required
def synchroniser_organigramme(id):
    """Synchroniser les données de l'organigramme avec les autres vues"""
    processus = Processus.query.get_or_404(id)
    
    try:
        # Synchroniser les positions des étapes
        etapes = EtapeProcessus.query.filter_by(processus_id=id).all()
        
        # Mettre à jour les indicateurs
        processus.nb_etapes = len(etapes)
        processus.nb_liens = LienProcessus.query.filter_by(processus_id=id).count()
        processus.derniere_sync_organigramme = datetime.utcnow()
        
        db.session.commit()
        
        flash('Organigramme synchronisé avec succès', 'success')
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la synchronisation: {str(e)}', 'error')
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:id>/statistiques-organigramme')
@login_required
def api_statistiques_organigramme(id):
    """API pour les statistiques de l'organigramme"""
    processus = Processus.query.get_or_404(id)
    
    stats = {
        'total_etapes': len(processus.etapes),
        'total_liens': LienProcessus.query.filter_by(processus_id=id).count(),
        'total_zones_risque': ZoneRisqueOrganigramme.query.filter_by(processus_id=id).count(),
        'types_etapes': {},
        'derniere_maj': processus.updated_at.isoformat() if processus.updated_at else None
    }
    
    # Compter les types d'étapes
    for etape in processus.etapes:
        type_etape = etape.type_etape or 'action'
        if type_etape not in stats['types_etapes']:
            stats['types_etapes'][type_etape] = 0
        stats['types_etapes'][type_etape] += 1
    
    return jsonify(stats)



@app.route('/api/processus/<int:processus_id>/organigramme')
@login_required
def api_organigramme_fluide(processus_id):
    """API pour l'organigramme fluide"""
    processus = Processus.query.get_or_404(processus_id)
    etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).order_by(EtapeProcessus.ordre).all()
    liens = LienProcessus.query.filter_by(processus_id=processus_id).all()
    zones_risque = ZoneRisqueOrganigramme.query.filter_by(processus_id=processus_id).all()
    
    return jsonify({
        'processus': {'id': processus.id, 'nom': processus.nom},
        'etapes': [{
            'id': e.id, 'nom': e.nom, 'description': e.description,
            'type_etape': e.type_etape, 'ordre': e.ordre,
            'position_x': e.position_x or e.ordre * 250,
            'position_y': e.position_y or 100
        } for e in etapes],
        'liens': [{
            'id': l.id, 'source': l.etape_source_id, 'cible': l.etape_cible_id,
            'type': l.type_lien, 'label': l.label
        } for l in liens],
        'zones_risque': [{
            'id': z.id, 'nom': z.nom, 'niveau': z.niveau_risque,
            'couleur': z.couleur, 'etapes': [int(x) for x in z.etapes_associees.split(',')] if z.etapes_associees else []
        } for z in zones_risque]
    })



# API pour les données de l'organigramme
@app.route('/api/processus/<int:processus_id>/organigramme')
@login_required
def api_organigramme_simple(processus_id):
    """API simple pour l'organigramme"""
    processus = Processus.query.get_or_404(processus_id)
    etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).order_by(EtapeProcessus.ordre).all()
    liens = LienProcessus.query.filter_by(processus_id=processus_id).all()
    zones_risque = ZoneRisqueProcessus.query.filter_by(processus_id=processus_id).all()
    
    return jsonify({
        'processus': {
            'id': processus.id,
            'nom': processus.nom
        },
        'etapes': [{
            'id': e.id,
            'nom': e.nom,
            'description': e.description,
            'type_etape': e.type_etape,
            'ordre': e.ordre,
            'position_x': e.position_x or e.ordre * 250,
            'position_y': e.position_y or 100,
            'responsable': e.responsable.username if e.responsable else None
        } for e in etapes],
        'liens': [{
            'id': l.id,
            'source': l.etape_source_id,
            'cible': l.etape_cible_id,
            'type': l.type_lien,
            'label': l.label
        } for l in liens],
        'zones_risque': [{
            'id': z.id,
            'nom': z.nom,
            'niveau': z.niveau_risque,
            'couleur': z.couleur,
            'etapes': [int(x) for x in z.etape_ids.split(',')] if z.etape_ids else []
        } for z in zones_risque]
    })



# Route pour mettre à jour une ligne
@app.route('/api/processus/<int:processus_id>/lignes/<int:ligne_id>', methods=['PUT'])
@login_required
def api_mettre_a_jour_ligne(processus_id, ligne_id):
    """Mettre à jour une ligne - NOUVELLE ROUTE"""
    try:
        data = request.get_json()
        ligne = LigneOrganisation.query.filter_by(id=ligne_id, processus_id=processus_id).first_or_404()
        
        if 'x' in data:
            ligne.position_x = data['x']
        if 'y' in data:
            ligne.position_y = data['y']
        if 'couleur' in data:
            ligne.couleur = data['couleur']
        if 'epaisseur' in data:
            ligne.epaisseur = data['epaisseur']
        if 'style' in data:
            ligne.style = data['style']
            
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/organigramme/charger')
@login_required
def api_charger_organigramme(processus_id):
    """API pour charger les données de l'organigramme - CORRIGÉE"""
    try:
        print(f"🔄 Chargement organigramme pour processus {processus_id}")
        
        processus = Processus.query.get_or_404(processus_id)
        
        # Récupérer les étapes avec leurs positions
        etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).all()
        print(f"📊 {len(etapes)} étapes trouvées")
        
        # Récupérer les liens
        liens = LienProcessus.query.filter_by(processus_id=processus_id).all()
        print(f"🔗 {len(liens)} liens trouvés")
        
        # Formater les données des étapes
        etapes_data = []
        for etape in etapes:
            etape_data = {
                'id': etape.id,
                'nom': etape.nom,
                'description': etape.description or '',
                'type_etape': etape.type_etape or 'action',
                'ordre': etape.ordre,
                'x': etape.position_x or (etape.ordre * 250),  # Fallback si position null
                'y': etape.position_y or 100,  # Fallback si position null
                'couleur': etape.couleur or '#007bff',
                'responsable': etape.responsable.username if etape.responsable else None
            }
            etapes_data.append(etape_data)
            print(f"  📍 Étape {etape.id}: {etape.nom} - ({etape_data['x']}, {etape_data['y']})")
        
        # Formater les données des liens
        liens_data = []
        for lien in liens:
            lien_data = {
                'id': lien.id,
                'source': lien.etape_source_id,
                'cible': lien.etape_cible_id,
                'type': lien.type_lien or 'sequence',
                'label': lien.label or ''
            }
            liens_data.append(lien_data)
            print(f"  🔗 Lien {lien.id}: {lien.etape_source_id} → {lien.etape_cible_id}")
        
        response_data = {
            'success': True,
            'etapes': etapes_data,
            'liens': liens_data,
            'processus': {
                'id': processus.id,
                'nom': processus.nom,
                'largeur_canvas': processus.largeur_canvas or 2000,
                'hauteur_canvas': processus.hauteur_canvas or 1500
            }
        }
        
        print(f"✅ Organigramme chargé avec succès: {len(etapes_data)} étapes, {len(liens_data)} liens")
        return jsonify(response_data)
        
    except Exception as e:
        print(f"❌ ERREUR chargement organigramme: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return jsonify({
            'success': False, 
            'error': f'Erreur lors du chargement: {str(e)}',
            'etapes': [],
            'liens': []
        }), 500

    
@app.route('/api/processus/<int:processus_id>/lignes/<int:ligne_id>', methods=['DELETE'])
@login_required
def api_supprimer_ligne(processus_id, ligne_id):
    """Supprimer une ligne d'organisation"""
    try:
        ligne = LigneOrganisation.query.filter_by(id=ligne_id, processus_id=processus_id).first_or_404()
        
        db.session.delete(ligne)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/processus/<int:processus_id>/titres/<int:titre_id>', methods=['DELETE'])
@login_required
def api_supprimer_titre(processus_id, titre_id):
    """Supprimer un titre d'organisation"""
    try:
        titre = TitreOrganisation.query.filter_by(id=titre_id, processus_id=processus_id).first_or_404()
        
        db.session.delete(titre)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
    

@app.route('/api/etape/<int:etape_id>', methods=['PUT'])
@login_required
def api_modifier_etape(etape_id):
    """Modifier une étape - VERSION UNIQUE"""
    try:
        data = request.get_json()
        print(f"🔄 Modification étape {etape_id}:", data)
        
        if not data:
            return jsonify({'success': False, 'error': 'Données manquantes'}), 400
        
        etape = EtapeProcessus.query.get_or_404(etape_id)
        
        # Mettre à jour les champs
        if 'nom' in data:
            etape.nom = data['nom']
        if 'type_etape' in data:
            etape.type_etape = data['type_etape']
        if 'description' in data:
            etape.description = data['description']
        if 'position_x' in data:
            etape.position_x = int(data['position_x'])
        if 'position_y' in data:
            etape.position_y = int(data['position_y'])
        if 'couleur' in data:
            etape.couleur = data['couleur']
        if 'responsable_id' in data:
            etape.responsable_id = data['responsable_id'] if data['responsable_id'] else None
        
        etape.updated_at = datetime.utcnow()
        db.session.commit()
        
        # Synchronisation
        synchroniser_organigramme_complet(etape.processus_id)
        
        return jsonify({
            'success': True,
            'etape': {
                'id': etape.id,
                'nom': etape.nom,
                'type_etape': etape.type_etape,
                'position_x': etape.position_x,
                'position_y': etape.position_y,
                'couleur': etape.couleur
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur modification étape: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/etape/<int:etape_id>/position', methods=['POST'])
@login_required
def api_update_position_etape(etape_id):
    """Mettre à jour la position d'une étape"""
    etape = EtapeProcessus.query.get_or_404(etape_id)
    data = request.get_json()
    
    etape.position_x = data.get('x', etape.position_x)
    etape.position_y = data.get('y', etape.position_y)
    
    db.session.commit()
    
    return jsonify({'success': True})


# Créer une zone de risque
@app.route('/api/processus/<int:processus_id>/zone-risque', methods=['POST'])
@login_required
def api_creer_zone_risque(processus_id):
    """Créer une zone de risque"""
    data = request.get_json()
    
    zone = ZoneRisqueProcessus(
        processus_id=processus_id,
        nom=data['nom'],
        description=data.get('description', ''),
        niveau_risque=data.get('niveau', 'moyen'),
        etape_ids=','.join(map(str, data['etapes'])),
        couleur=data.get('couleur', '#ffeb3b')
    )
    
    db.session.add(zone)
    db.session.commit()
    
    return jsonify({'success': True, 'zone_id': zone.id})

# Dupliquer une étape
@app.route('/api/etape/<int:etape_id>/dupliquer', methods=['POST'])
@login_required
def api_dupliquer_etape(etape_id):
    """Dupliquer une étape"""
    etape_originale = EtapeProcessus.query.get_or_404(etape_id)
    
    nouvelle_etape = EtapeProcessus(
        processus_id=etape_originale.processus_id,
        ordre=etape_originale.ordre + 0.1,
        nom=f"{etape_originale.nom} (copie)",
        description=etape_originale.description,
        type_etape=etape_originale.type_etape,
        responsable_id=etape_originale.responsable_id,
        position_x=etape_originale.position_x + 50,
        position_y=etape_originale.position_y + 50
    )
    
    db.session.add(nouvelle_etape)
    db.session.commit()
    
    return jsonify({'success': True, 'nouvelle_etape_id': nouvelle_etape.id})

@app.route('/api/processus/<int:processus_id>/etapes', methods=['POST'])
@login_required
def api_creer_etape(processus_id):
    """Créer une étape - VERSION UNIQUE"""
    try:
        data = request.get_json()
        print(f"🆕 Création étape:", data)
        
        if not data:
            return jsonify({'success': False, 'error': 'Données manquantes'}), 400
        
        nom = data.get('nom', 'Nouvelle étape')
        type_etape = data.get('type_etape', 'action')
        
        # Trouver le prochain ordre
        derniere_etape = EtapeProcessus.query.filter_by(
            processus_id=processus_id
        ).order_by(EtapeProcessus.ordre.desc()).first()
        
        ordre = (derniere_etape.ordre + 1) if derniere_etape else 1
        
        # Créer l'étape
        etape = EtapeProcessus(
            processus_id=processus_id,
            ordre=ordre,
            nom=nom,
            description=data.get('description', ''),
            type_etape=type_etape,
            position_x=data.get('position_x', ordre * 200),
            position_y=data.get('position_y', 100),
            couleur=data.get('couleur', '#007bff'),
            responsable_id=data.get('responsable_id')
        )
        
        db.session.add(etape)
        db.session.commit()
        
        print(f"✅ Étape créée: {etape.id}")
        
        # Synchronisation
        synchroniser_organigramme_complet(processus_id)
        
        return jsonify({
            'success': True,
            'etape': {
                'id': etape.id,
                'nom': etape.nom,
                'type_etape': etape.type_etape,
                'position_x': etape.position_x,
                'position_y': etape.position_y,
                'couleur': etape.couleur,
                'ordre': etape.ordre
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur création étape: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500


    
@app.route('/api/debug/processus/<int:processus_id>')
@login_required
def debug_processus(processus_id):
    """Route de débogage pour vérifier les données"""
    processus = Processus.query.get_or_404(processus_id)
    
    etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).all()
    liens = LienProcessus.query.filter_by(processus_id=processus_id).all()
    
    debug_info = {
        'processus': {
            'id': processus.id,
            'nom': processus.nom,
            'nb_etapes': len(etapes),
            'nb_liens': len(liens)
        },
        'etapes': [
            {
                'id': e.id,
                'nom': e.nom,
                'type': e.type_etape,
                'position_x': e.position_x,
                'position_y': e.position_y,
                'ordre': e.ordre
            } for e in etapes
        ],
        'liens': [
            {
                'id': l.id,
                'source': l.etape_source_id,
                'cible': l.etape_cible_id,
                'type': l.type_lien
            } for l in liens
        ]
    }
    
    return jsonify(debug_info)

# ============================================================================
# ROUTES POUR LE TÉLÉCHARGEMENT DES FICHIERS/PREUVES
# ============================================================================

# ============================================================================
# ROUTES POUR L'UPLOAD MULTIPLE DE PREUVES
# ============================================================================

@app.route('/audit/<int:audit_id>/upload-multiple-preuves', methods=['POST'])
@csrf.exempt
@login_required
def upload_multiple_preuves(audit_id):
    """Uploader plusieurs preuves en une seule fois pour un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    if 'preuves[]' not in request.files:
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    fichiers = request.files.getlist('preuves[]')
    fichiers_uploades = 0
    
    for fichier in fichiers:
        if fichier and fichier.filename:
            if allowed_file(fichier.filename):
                try:
                    # Générer un nom de fichier unique
                    filename = secure_filename(fichier.filename)
                    unique_filename = f"{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{filename}"
                    
                    # Créer le dossier s'il n'existe pas
                    upload_folder = 'static/uploads/preuves'
                    os.makedirs(upload_folder, exist_ok=True)
                    
                    # Sauvegarder le fichier
                    filepath = os.path.join(upload_folder, unique_filename)
                    fichier.save(filepath)
                    
                    # Journaliser l'action
                    journaliser_action_audit(
                        audit_id=audit_id,
                        action_type='upload_multiple_preuves',
                        user_id=current_user.id,
                        details={
                            'filename': filename,
                            'unique_filename': unique_filename
                        }
                    )
                    
                    fichiers_uploades += 1
                    
                except Exception as e:
                    flash(f'Erreur lors de l\'upload de {fichier.filename}: {str(e)}', 'error')
            else:
                flash(f'Type de fichier non autorisé: {fichier.filename}', 'error')
    
    if fichiers_uploades > 0:
        flash(f'{fichiers_uploades} fichier(s) uploadé(s) avec succès', 'success')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/audit/<int:audit_id>/constatation/<int:constatation_id>/upload-multiple-preuves', methods=['POST'])
@csrf.exempt
@login_required
def upload_multiple_preuves_constatation(audit_id, constatation_id):
    """Uploader plusieurs preuves pour une constatation spécifique"""
    constatation = Constatation.query.get_or_404(constatation_id)
    
    # Vérifier que la constatation appartient bien à l'audit
    if constatation.audit_id != audit_id:
        flash('Cette constatation ne fait pas partie de cet audit', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    if 'preuves[]' not in request.files:
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    fichiers = request.files.getlist('preuves[]')
    fichiers_uploades = 0
    preuves_filenames = []
    
    for fichier in fichiers:
        if fichier and fichier.filename:
            if allowed_file(fichier.filename):
                try:
                    # Générer un nom de fichier unique
                    filename = secure_filename(fichier.filename)
                    unique_filename = f"preuve_{constatation_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{filename}"
                    
                    # Créer le dossier s'il n'existe pas
                    upload_folder = 'static/uploads/preuves'
                    os.makedirs(upload_folder, exist_ok=True)
                    
                    # Sauvegarder le fichier
                    filepath = os.path.join(upload_folder, unique_filename)
                    fichier.save(filepath)
                    
                    preuves_filenames.append(unique_filename)
                    fichiers_uploades += 1
                    
                except Exception as e:
                    flash(f'Erreur lors de l\'upload de {fichier.filename}: {str(e)}', 'error')
            else:
                flash(f'Type de fichier non autorisé: {fichier.filename}', 'error')
    
    # Mettre à jour la constatation avec les nouvelles preuves
    if preuves_filenames:
        nouvelles_preuves = ','.join(preuves_filenames)
        if constatation.preuves:
            constatation.preuves = f"{constatation.preuves},{nouvelles_preuves}"
        else:
            constatation.preuves = nouvelles_preuves
        
        constatation.updated_at = datetime.utcnow()
        db.session.commit()
        
        # Journaliser l'action
        journaliser_action_audit(
            audit_id=audit_id,
            action_type='upload_multiple_preuves_constatation',
            user_id=current_user.id,
            details={
                'constatation_id': constatation_id,
                'fichiers_uploades': fichiers_uploades
            }
        )
        
        flash(f'{fichiers_uploades} preuve(s) ajoutée(s) à la constatation', 'success')
    
    return redirect(url_for('detail_audit', id=audit_id))

# ============================================================================
# ROUTES POUR LE TÉLÉCHARGEMENT DE TOUTES LES PREUVES D'UN AUDIT
# ============================================================================

@app.route('/audit/<int:audit_id>/download-all-preuves')
@login_required
def download_all_preuves(audit_id):
    """Télécharger toutes les preuves d'un audit sous forme d'archive ZIP"""
    audit = Audit.query.get_or_404(audit_id)
    
    try:
        import zipfile
        import io
        import tempfile
        
        # Créer un fichier ZIP en mémoire
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Récupérer toutes les constatations de l'audit
            constatations = Constatation.query.filter_by(audit_id=audit_id).all()
            
            fichiers_ajoutes = 0
            
            for constatation in constatations:
                if constatation.preuves:
                    preuves_list = constatation.get_preuves_list
                    
                    for preuve_filename in preuves_list:
                        # Chemin complet du fichier
                        file_path = os.path.join('static/uploads/preuves', preuve_filename)
                        
                        # Vérifier si le fichier existe
                        if os.path.exists(file_path):
                            # Ajouter au ZIP avec un chemin organisé
                            zip_path = f"preuves/{constatation.reference}/{preuve_filename}"
                            zip_file.write(file_path, zip_path)
                            fichiers_ajoutes += 1
        
        if fichiers_ajoutes == 0:
            flash('Aucune preuve à télécharger', 'warning')
            return redirect(url_for('detail_audit', id=audit_id))
        
        zip_buffer.seek(0)
        
        # Journaliser l'action
        journaliser_action_audit(
            audit_id=audit_id,
            action_type='download_all_preuves',
            user_id=current_user.id,
            details={'fichiers_ajoutes': fichiers_ajoutes}
        )
        
        # Retourner le fichier ZIP
        return send_file(
            zip_buffer,
            as_attachment=True,
            download_name=f"preuves_audit_{audit.reference}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip",
            mimetype='application/zip'
        )
        
    except Exception as e:
        flash(f'Erreur lors de la création de l\'archive: {str(e)}', 'error')
        return redirect(url_for('detail_audit', id=audit_id))

@app.route('/download/preuve/<filename>')
@login_required
def download_preuve(filename):
    """Télécharger une preuve jointe à une constatation"""
    try:
        # Dossier où sont stockées les preuves
        upload_folder = 'static/uploads/preuves'
        file_path = os.path.join(upload_folder, filename)
        
        # Vérifier si le fichier existe
        if not os.path.exists(file_path):
            flash('Fichier non trouvé', 'error')
            return redirect(request.referrer or url_for('index'))
        
        # Envoyer le fichier
        return send_file(file_path, as_attachment=True)
        
    except Exception as e:
        flash(f'Erreur lors du téléchargement: {str(e)}', 'error')
        return redirect(request.referrer or url_for('index'))

    
@app.route('/api/processus/<int:processus_id>/liens', methods=['GET', 'POST'])
@login_required
def api_liens_processus(processus_id):
    """API pour gérer les liens - CORRIGÉE"""
    if request.method == 'GET':
        try:
            liens = LienProcessus.query.filter_by(processus_id=processus_id).all()
            return jsonify([{
                'id': l.id,
                'source': l.etape_source_id,
                'cible': l.etape_cible_id,
                'type': l.type_lien,
                'label': l.label or '',
                'created_at': l.created_at.isoformat() if l.created_at else None
            } for l in liens])
        except Exception as e:
            print(f"❌ Erreur chargement liens: {e}")
            return jsonify({'error': str(e)}), 500
    
    elif request.method == 'POST':
        try:
            data = request.get_json()
            
            # Vérifier si le lien existe déjà
            lien_existant = LienProcessus.query.filter_by(
                processus_id=processus_id,
                etape_source_id=data['source'],
                etape_cible_id=data['cible']
            ).first()
            
            if lien_existant:
                return jsonify({'success': False, 'error': 'Ce lien existe déjà'})
            
            lien = LienProcessus(
                processus_id=processus_id,
                etape_source_id=data['source'],
                etape_cible_id=data['cible'],
                type_lien=data.get('type', 'sequence'),
                label=data.get('label', '')
            )
            
            db.session.add(lien)
            db.session.commit()
            
            return jsonify({
                'success': True,
                'lien': {
                    'id': lien.id,
                    'source': lien.etape_source_id,
                    'cible': lien.etape_cible_id,
                    'type': lien.type_lien,
                    'label': lien.label
                }
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/risque/<int:id>/dupliquer')
@login_required
def dupliquer_risque(id):
    """Dupliquer un risque existant"""
    risque_original = Risque.query.get_or_404(id)
    
    # Générer une nouvelle référence
    dernier_risque = Risque.query.order_by(Risque.id.desc()).first()
    nouvelle_ref = f"RISQ-{(dernier_risque.id + 1) if dernier_risque else 1:04d}"
    
    # Créer la copie du risque
    nouveau_risque = Risque(
        reference=nouvelle_ref,
        intitule=f"{risque_original.intitule} (Copie)",
        description=risque_original.description,
        processus_concerne=risque_original.processus_concerne,
        categorie=risque_original.categorie,
        type_risque=risque_original.type_risque,
        cause_racine=risque_original.cause_racine,
        consequences=risque_original.consequences,
        cartographie_id=risque_original.cartographie_id,
        created_by=current_user.id
    )
    
    db.session.add(nouveau_risque)
    db.session.commit()
    
    flash('Risque dupliqué avec succès', 'success')
    return redirect(url_for('detail_cartographie', id=risque_original.cartographie_id))

@app.route('/risque/<int:id>/kri/creer-rapide', methods=['POST'])
@login_required
def creer_kri_rapide(id):
    """Créer un KRI rapide pour un risque"""
    risque = Risque.query.get_or_404(id)
    
    # Vérifier si un KRI existe déjà
    kri_existant = KRI.query.filter_by(risque_id=id).first()
    if kri_existant:
        flash('Un KRI existe déjà pour ce risque', 'error')
        return redirect(url_for('detail_risque', id=id))
    
    nom = request.form.get('nom', f"KRI {risque.reference}")
    unite_mesure = request.form.get('unite_mesure', 'Unité')
    seuil_alerte = request.form.get('seuil_alerte')
    seuil_critique = request.form.get('seuil_critique')
    
    kri = KRI(
        risque_id=id,
        nom=nom,
        description=f"KRI automatique pour le risque {risque.reference}",
        unite_mesure=unite_mesure,
        frequence_mesure='mensuel',
        seuil_alerte=float(seuil_alerte) if seuil_alerte else None,
        seuil_critique=float(seuil_critique) if seuil_critique else None,
        responsable_mesure_id=current_user.id
    )
    
    db.session.add(kri)
    db.session.commit()
    
    flash('KRI créé avec succès', 'success')
    return redirect(url_for('detail_risque', id=id))

@app.route('/api/risque/<int:id>/statut')
@login_required
def api_statut_risque(id):
    """API pour récupérer le statut d'un risque"""
    risque = Risque.query.get_or_404(id)
    
    derniere_eval = EvaluationRisque.query.filter_by(
        risque_id=id
    ).order_by(EvaluationRisque.created_at.desc()).first()
    
    kri = KRI.query.filter_by(risque_id=id).first()
    
    return jsonify({
        'reference': risque.reference,
        'intitule': risque.intitule,
        'est_evalue': derniere_eval is not None,
        'niveau_risque': derniere_eval.niveau_risque if derniere_eval else 'Non évalué',
        'score': derniere_eval.score_risque if derniere_eval else 0,
        'a_kri': kri is not None,
        'is_archived': risque.is_archived if hasattr(risque, 'is_archived') else False
    })

@app.route('/cartographie/<int:id>/export/matrice')
@login_required
def export_matrice_cartographie(id):
    """Exporter la matrice de risques d'une cartographie"""
    cartographie = Cartographie.query.get_or_404(id)
    
    # Récupérer toutes les évaluations des risques de cette cartographie
    evaluations = []
    for risque in cartographie.risques:
        if hasattr(risque, 'is_archived') and risque.is_archived:
            continue
        if risque.evaluations:
            derniere_evaluation = max(risque.evaluations, key=lambda x: x.created_at)
            evaluations.append(derniere_evaluation)
    
    # Générer la matrice
    matrice_image = generer_matrice_risques(evaluations, 'classique')
    
    # Retourner l'image en réponse directe
    from flask import Response
    image_data = base64.b64decode(matrice_image)
    
    response = Response(image_data, mimetype='image/png')
    response.headers['Content-Disposition'] = f'attachment; filename=matrice_{cartographie.nom}_{datetime.now().strftime("%Y%m%d")}.png'
    
    return response

@app.route('/cartographie/<int:id>/risques/non-evalues')
@login_required
def risques_non_evalues(id):
    """Liste des risques non évalués d'une cartographie"""
    cartographie = Cartographie.query.get_or_404(id)
    
    risques_non_evalues = []
    for risque in cartographie.risques:
        if hasattr(risque, 'is_archived') and risque.is_archived:
            continue
        if not risque.evaluations:
            risques_non_evalues.append(risque)
    
    return render_template('cartographie/risques_non_evalues.html',
                         cartographie=cartographie,
                         risques_non_evalues=risques_non_evalues)

@app.route('/risque/evaluation/multiple', methods=['POST'])
@login_required
def evaluation_multiple_risques():
    """Évaluation multiple de risques"""
    risque_ids = request.form.getlist('risque_ids')
    impact = int(request.form.get('impact', 0))
    probabilite = int(request.form.get('probabilite', 0))
    commentaire = request.form.get('commentaire', 'Évaluation multiple')
    
    if not risque_ids or impact == 0 or probabilite == 0:
        flash('Veuillez sélectionner des risques et des niveaux d\'évaluation', 'error')
        return redirect(request.referrer or url_for('dashboard'))
    
    risques_evalues = 0
    for risque_id in risque_ids:
        risque = Risque.query.get(int(risque_id))
        if risque:
            # Calculer le score et le niveau
            score_risque = impact * probabilite
            niveau_risque, couleur = calculer_niveau_risque(impact, probabilite)
            
            evaluation = EvaluationRisque(
                risque_id=risque.id,
                type_evaluation='multiple',
                evaluateur_id=current_user.id,
                impact=impact,
                probabilite=probabilite,
                niveau_maitrise=3,
                commentaire=f"{commentaire} - {risque.reference}",
                score_risque=score_risque,
                niveau_risque=niveau_risque,
                statut='valide'
            )
            
            db.session.add(evaluation)
            risques_evalues += 1
    
    db.session.commit()
    flash(f'{risques_evalues} risques évalués avec succès', 'success')
    return redirect(request.referrer or url_for('dashboard'))

# Routes pour les rapports avancés
@app.route('/rapports/matrices/comparaison')
@login_required
def rapport_comparaison_matrices():
    """Rapport de comparaison entre différentes matrices"""
    cartographies = Cartographie.query.all()
    
    matrices_data = []
    for cartographie in cartographies:
        evaluations = []
        for risque in cartographie.risques:
            if hasattr(risque, 'is_archived') and risque.is_archived:
                continue
            if risque.evaluations:
                derniere_eval = max(risque.evaluations, key=lambda x: x.created_at)
                evaluations.append(derniere_eval)
        
        if evaluations:
            matrice_classique = generer_matrice_risques(evaluations, 'classique')
            matrices_data.append({
                'cartographie': cartographie,
                'matrice': matrice_classique,
                'nb_risques': len(evaluations)
            })
    
    return render_template('rapports/comparaison_matrices.html',
                         matrices_data=matrices_data)

@app.route('/api/cartographie/<int:id>/stats')
@login_required
def api_stats_cartographie(id):
    """API pour les statistiques d'une cartographie"""
    cartographie = Cartographie.query.get_or_404(id)
    
    stats = {
        'total_risques': 0,
        'risques_evalues': 0,
        'risques_non_evalues': 0,
        'repartition_niveaux': {
            'Critique': 0,
            'Élevé': 0,
            'Moyen': 0,
            'Faible': 0
        },
        'moyenne_scores': 0
    }
    
    scores = []
    for risque in cartographie.risques:
        if hasattr(risque, 'is_archived') and risque.is_archived:
            continue
            
        stats['total_risques'] += 1
        
        if risque.evaluations:
            stats['risques_evalues'] += 1
            derniere_eval = max(risque.evaluations, key=lambda x: x.created_at)
            niveau = derniere_eval.niveau_risque
            stats['repartition_niveaux'][niveau] += 1
            scores.append(derniere_eval.score_risque)
        else:
            stats['risques_non_evalues'] += 1
    
    if scores:
        stats['moyenne_scores'] = round(sum(scores) / len(scores), 2)
    
    return jsonify(stats)

# Route pour le tableau de bord des risques
@app.route('/risques/dashboard')
@login_required
def dashboard_risques():
    """Tableau de bord consolidé des risques"""
    # Récupérer toutes les cartographies
    cartographies = Cartographie.query.all()
    
    # Statistiques globales - EXCLURE LES RISQUES ARCHIVÉS
    total_risques = Risque.query.filter_by(is_archived=False).count()
    total_risques_evalues = db.session.query(Risque).join(EvaluationRisque).filter(
        Risque.is_archived == False  # ← EXCLURE LES RISQUES ARCHIVÉS
    ).distinct().count()
    
    # Risques critiques récents (moins de 30 jours) - EXCLURE LES RISQUES ARCHIVÉS
    date_limite = datetime.now() - timedelta(days=30)
    risques_critiques_recents = []
    
    for risque in Risque.query.filter_by(is_archived=False).all():  # ← FILTRER LES RISQUES NON ARCHIVÉS
        if risque.evaluations:
            derniere_eval = max(risque.evaluations, key=lambda x: x.created_at)
            if derniere_eval.niveau_risque in ['Critique', 'Élevé'] and derniere_eval.created_at >= date_limite:
                risques_critiques_recents.append({
                    'risque': risque,
                    'evaluation': derniere_eval
                })
    
    # Répartition par catégorie - EXCLURE LES RISQUES ARCHIVÉS
    repartition_categories = db.session.query(
        Risque.categorie,
        db.func.count(Risque.id)
    ).filter_by(is_archived=False).group_by(Risque.categorie).all()
    
    # Cartographies avec le plus de risques - EXCLURE LES RISQUES ARCHIVÉS
    cartographies_actives = []
    for cartographie in cartographies:
        nb_risques = len([r for r in cartographie.risques if not getattr(r, 'is_archived', False)])
        if nb_risques > 0:
            cartographies_actives.append({
                'cartographie': cartographie,
                'nb_risques': nb_risques
            })
    
    # Trier par nombre de risques décroissant
    cartographies_actives.sort(key=lambda x: x['nb_risques'], reverse=True)
    
    return render_template('dashboard_risques.html',
                         total_risques=total_risques,
                         total_risques_evalues=total_risques_evalues,
                         risques_critiques_recents=risques_critiques_recents,
                         repartition_categories=repartition_categories,
                         cartographies_actives=cartographies_actives[:5])


# Route pour la recherche avancée des risques
@app.route('/risques/recherche')
@login_required
def recherche_risques():
    """Recherche avancée dans les risques"""
    query = request.args.get('q', '')
    categorie = request.args.get('categorie', '')
    niveau_risque = request.args.get('niveau_risque', '')
    cartographie_id = request.args.get('cartographie_id', '')
    
    # Construction de la requête de base
    risques_query = Risque.query.filter_by(is_archived=False)
    
    # Filtres
    if query:
        risques_query = risques_query.filter(
            db.or_(
                Risque.reference.ilike(f'%{query}%'),
                Risque.intitule.ilike(f'%{query}%'),
                Risque.description.ilike(f'%{query}%')
            )
        )
    
    if categorie:
        risques_query = risques_query.filter_by(categorie=categorie)
    
    if cartographie_id:
        risques_query = risques_query.filter_by(cartographie_id=cartographie_id)
    
    risques = risques_query.all()
    
    # Filtre par niveau de risque si spécifié
    if niveau_risque:
        risques_filtres = []
        for risque in risques:
            if risque.evaluations:
                derniere_eval = max(risque.evaluations, key=lambda x: x.created_at)
                if derniere_eval.niveau_risque == niveau_risque:
                    risques_filtres.append(risque)
        risques = risques_filtres
    
    # Options pour les filtres
    categories = db.session.query(Risque.categorie).filter_by(is_archived=False).distinct().all()
    cartographies = Cartographie.query.all()
    
    return render_template('recherche_risques.html',
                         risques=risques,
                         query=query,
                         categories=categories,
                         cartographies=cartographies,
                         selected_categorie=categorie,
                         selected_niveau=niveau_risque,
                         selected_cartographie=cartographie_id)

# Export des données
@app.route('/export/risques')
@login_required
def export_risques():
    risques = Risque.query.all()
    data = []
    
    for risque in risques:
        derniere_eval = EvaluationRisque.query.filter_by(
            risque_id=risque.id, 
            statut='valide'
        ).order_by(EvaluationRisque.created_at.desc()).first()
        
        data.append({
            'reference': risque.reference,
            'intitule': risque.intitule,
            'categorie': risque.categorie,
            'impact': derniere_eval.impact if derniere_eval else None,
            'probabilite': derniere_eval.probabilite if derniere_eval else None,
            'niveau_risque': derniere_eval.niveau_risque if derniere_eval else 'Non évalué',
            'cartographie': risque.cartographie.nom
        })
    
    return jsonify(data)

# Ajoutez après les autres routes

# app.py - AJOUTER CETTE ROUTE API

@app.route('/api/guide-evaluation')
@login_required
def api_guide_evaluation():
    """API pour récupérer le guide d'évaluation"""
    try:
        sections = GuideEvaluation.query.filter_by(est_actif=True).order_by('ordre').all()
        
        return jsonify({
            'success': True,
            'sections': [{
                'id': section.id,
                'section': section.section,
                'titre': section.titre,
                'contenu': section.contenu,
                'ordre': section.ordre,
                'est_actif': section.est_actif
            } for section in sections]
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/audit/ajouter', methods=['POST'])
def ajouter_audit():
    nouveau = Audit(
        reference='REF001',
        titre='Audit Qualité',
        description='Description de l’audit',
        type_audit='interne'
    )
    db.session.add(nouveau)
    db.session.commit()
    return "Audit ajouté !"



# ============================================================================
# ROUTES MANQUANTES POUR LE MODULE AUDIT
# ============================================================================

@app.route('/audit/plans-action')
@csrf.exempt
@login_required
def liste_plans_action():
    """Liste de tous les plans d'action d'audit"""
    plans_action = PlanAction.query.all()
    
    # Statistiques pour le dashboard
    stats = {
        'total': len(plans_action),
        'en_attente': len([p for p in plans_action if p.statut == 'en_attente']),
        'en_cours': len([p for p in plans_action if p.statut == 'en_cours']),
        'termines': len([p for p in plans_action if p.statut == 'termine']),
        'retardes': len([p for p in plans_action if p.statut == 'retarde'])
    }
    
    return render_template('audit/plans_action.html', 
                         plans_action=plans_action,
                         stats=stats)

@app.route('/audit/rapports')
@login_required
def rapports_audit():
    """Page des rapports d'audit"""
    audits = Audit.query.all()
    
    # Statistiques pour les rapports
    constatations_total = sum(len(audit.constatations) for audit in audits)
    recommandations_total = sum(len(audit.recommandations) for audit in audits)
    plans_action_total = sum(len(audit.plans_action) for audit in audits)
    
    # Données pour les graphiques
    types_audit_data = {}
    for audit_type in ['interne', 'externe', 'qualite', 'conformite', 'securite', 'financier']:
        types_audit_data[audit_type] = Audit.query.filter_by(type_audit=audit_type).count()
    
    types_audit = {
        'labels': ['Interne', 'Externe', 'Qualité', 'Conformité', 'Sécurité', 'Financier'],
        'data': [
            types_audit_data['interne'],
            types_audit_data['externe'], 
            types_audit_data['qualite'],
            types_audit_data['conformite'],
            types_audit_data['securite'],
            types_audit_data['financier']
        ]
    }
    
    # Statuts des audits
    statuts_audit = {
        'labels': ['Planifié', 'En cours', 'Terminé', 'Annulé'],
        'data': [
            Audit.query.filter_by(statut='planifie').count(),
            Audit.query.filter_by(statut='en_cours').count(),
            Audit.query.filter_by(statut='termine').count(),
            Audit.query.filter_by(statut='annule').count()
        ]
    }
    
    return render_template('audit/rapports.html',
                         audits=audits,
                         constatations_total=constatations_total,
                         recommandations_total=recommandations_total,
                         plans_action_total=plans_action_total,
                         types_audit=types_audit,
                         statuts_audit=statuts_audit)




# ============================================================================
# ROUTES API POUR AUDIT
# ============================================================================

@app.route('/api/audit/statistiques-globales')
@login_required
def api_statistiques_audit_globales():
    """API pour les statistiques globales des audits"""
    audits = Audit.query.all()
    
    stats = {
        'total_audits': len(audits),
        'audits_en_cours': len([a for a in audits if a.statut == 'en_cours']),
        'audits_termines': len([a for a in audits if a.statut == 'termine']),
        'total_constatations': sum(len(a.constatations) for a in audits),
        'total_recommandations': sum(len(a.recommandations) for a in audits),
        'total_plans_action': sum(len(a.plans_action) for a in audits),
        'plans_action_en_retard': len([
            p for a in audits for p in a.plans_action 
            if p.date_fin_prevue and p.date_fin_prevue < datetime.now().date() and p.statut != 'termine'
        ])
    }
    
    return jsonify(stats)


@app.route('/audit/<int:audit_id>/constatation/nouvelle', methods=['POST'])
@csrf.exempt
@login_required
def nouvelle_constatation(audit_id):
    """Créer une nouvelle constatation avec tous les champs"""
    audit = Audit.query.get_or_404(audit_id)
    
    if not current_user.can_add_constatation(audit):
        flash('Vous n\'avez pas les permissions nécessaires', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    try:
        # Générer référence
        derniere_constat = Constatation.query.filter_by(audit_id=audit_id)\
                                            .order_by(Constatation.id.desc())\
                                            .first()
        nouvelle_ref = f"CON-{audit.reference.split('-')[1]}-{(derniere_constat.id + 1) if derniere_constat else 1:03d}"
        
        constatation = Constatation(
            reference=nouvelle_ref,
            description=request.form.get('description'),
            type_constatation=request.form.get('type_constatation'),
            gravite=request.form.get('gravite'),
            criticite=request.form.get('criticite'),
            processus_concerne=request.form.get('processus_concerne'),
            cause_racine=request.form.get('cause_racine'),
            documents_justificatifs=request.form.get('documents_justificatifs'),
            preuves=request.form.get('preuves'),
            statut='a_analyser',
            audit_id=audit_id,
            risque_id=request.form.get('risque_id') if request.form.get('risque_id') else None,
            created_by=current_user.id
        )
        
        db.session.add(constatation)
        db.session.commit()
        
        # Journaliser
        journaliser_action_audit(
            audit_id=audit_id,
            action_type='creation_constatation',
            user_id=current_user.id,
            details={
                'reference': nouvelle_ref,
                'type': constatation.type_constatation,
                'gravite': constatation.gravite
            }
        )
        
        # Notifier le responsable de l'audit
        if audit.responsable_id:
            creer_notification(
                type_notification='nouvelle_constatation',
                titre=f"Nouvelle constatation dans l'audit {audit.reference}",
                message=f"Une nouvelle constatation a été créée: {constatation.reference}",
                destinataire_id=audit.responsable_id,
                entite_type='constatation',
                entite_id=constatation.id
            )
        
        flash('Constatation créée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/constatation/<int:constatation_id>/upload-fichier', methods=['POST'])
@csrf.exempt
@login_required
def upload_fichier_constatation(constatation_id):
    """Uploader un fichier pour une constatation"""
    constatation = Constatation.query.get_or_404(constatation_id)
    
    if 'fichier' not in request.files:
        return jsonify({'success': False, 'message': 'Aucun fichier sélectionné'}), 400
    
    fichier = request.files['fichier']
    
    if fichier.filename == '':
        return jsonify({'success': False, 'message': 'Aucun fichier sélectionné'}), 400
    
    if fichier and allowed_file(fichier.filename):
        try:
            filename = secure_filename(fichier.filename)
            # Créer un dossier spécifique pour la constatation
            constat_folder = os.path.join(app.config['UPLOAD_FOLDER_RISQUES'], 
                                         f'constatation_{constatation_id}')
            os.makedirs(constat_folder, exist_ok=True)
            
            filepath = os.path.join(constat_folder, filename)
            fichier.save(filepath)
            
            # Mettre à jour la liste des fichiers
            fichiers_ids = constatation.fichiers_ids or ''
            nouveaux_fichiers = fichiers_ids + f'{filename},' if fichiers_ids else f'{filename},'
            constatation.fichiers_ids = nouveaux_fichiers
            constatation.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Journaliser
            journaliser_action_audit(
                audit_id=constatation.audit_id,
                action_type='upload_fichier_constatation',
                user_id=current_user.id,
                details={'fichier': filename, 'constatation': constatation.reference}
            )
            
            return jsonify({
                'success': True,
                'message': 'Fichier uploadé avec succès',
                'filename': filename
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500
    
    return jsonify({'success': False, 'message': 'Type de fichier non autorisé'}), 400

@app.route('/plan-action/<int:plan_id>/sous-action/ajouter', methods=['POST'])
@csrf.exempt
@login_required
def ajouter_sous_action(plan_id):
    """Ajouter une sous-action à un plan d'action"""
    plan_action = PlanAction.query.get_or_404(plan_id)
    
    try:
        # Récupérer les données du formulaire
        description = request.form.get('description', '').strip()
        date_debut = request.form.get('date_debut')
        date_fin_prevue = request.form.get('date_fin_prevue')
        responsable_id = request.form.get('responsable_id')
        pourcentage_realisation = request.form.get('pourcentage_realisation', '0')
        
        # Validation
        if not description:
            flash('La description est requise', 'error')
            return redirect(url_for('detail_plan_action', plan_id=plan_id))
        
        # Générer une référence
        dernier_sous_action = SousAction.query.filter_by(plan_action_id=plan_id)\
                                              .order_by(SousAction.id.desc())\
                                              .first()
        reference = f"SA-{plan_id:03d}-{(dernier_sous_action.id + 1) if dernier_sous_action else 1:03d}"
        
        # Créer la sous-action
        sous_action = SousAction(
            plan_action_id=plan_id,
            reference=reference,
            description=description,
            date_debut=datetime.strptime(date_debut, '%Y-%m-%d').date() if date_debut else None,
            date_fin_prevue=datetime.strptime(date_fin_prevue, '%Y-%m-%d').date() if date_fin_prevue else None,
            responsable_id=int(responsable_id) if responsable_id else None,
            pourcentage_realisation=int(pourcentage_realisation),
            statut='a_faire' if int(pourcentage_realisation) == 0 else 'en_cours'
        )
        
        db.session.add(sous_action)
        db.session.commit()
        
        # Mettre à jour la progression du plan parent
        plan_action.updated_at = datetime.utcnow()
        db.session.commit()
        
        flash('Sous-action ajoutée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'ajout: {str(e)}', 'error')
    
    return redirect(url_for('detail_plan_action', plan_id=plan_id))

@app.route('/sous-action/<int:sous_action_id>/modifier', methods=['POST'])
@csrf.exempt
@login_required
def modifier_sous_action(sous_action_id):
    """Modifier une sous-action"""
    sous_action = SousAction.query.get_or_404(sous_action_id)
    
    try:
        # Récupérer les données du formulaire
        sous_action.description = request.form.get('description', '').strip()
        
        # Dates
        date_debut = request.form.get('date_debut')
        date_fin_prevue = request.form.get('date_fin_prevue')
        
        if date_debut:
            sous_action.date_debut = datetime.strptime(date_debut, '%Y-%m-%d').date()
        if date_fin_prevue:
            sous_action.date_fin_prevue = datetime.strptime(date_fin_prevue, '%Y-%m-%d').date()
        
        # Responsable
        responsable_id = request.form.get('responsable_id')
        sous_action.responsable_id = int(responsable_id) if responsable_id else None
        
        # Pourcentage et statut
        pourcentage = request.form.get('pourcentage_realisation', '0')
        sous_action.pourcentage_realisation = int(pourcentage)
        
        # Mettre à jour le statut en fonction du pourcentage
        if int(pourcentage) == 0:
            sous_action.statut = 'a_faire'
        elif int(pourcentage) < 100:
            sous_action.statut = 'en_cours'
        else:
            sous_action.statut = 'termine'
            sous_action.date_fin_reelle = datetime.utcnow().date()
        
        sous_action.updated_at = datetime.utcnow()
        db.session.commit()
        
        flash('Sous-action modifiée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la modification: {str(e)}', 'error')
    
    return redirect(url_for('detail_plan_action', plan_id=sous_action.plan_action_id))


@app.route('/sous-action/<int:sous_action_id>/maj-progression', methods=['POST'])
@csrf.exempt
@login_required
def maj_progression_sous_action(sous_action_id):
    """Mettre à jour la progression d'une sous-action"""
    sous_action = SousAction.query.get_or_404(sous_action_id)
    plan = sous_action.plan_action
    
    if not current_user.can_edit_plan(plan):
        return jsonify({'success': False, 'message': 'Permission refusée'}), 403
    
    try:
        ancienne_progression = sous_action.pourcentage_realisation
        nouvelle_progression = int(request.form.get('progression', 0))
        
        sous_action.pourcentage_realisation = nouvelle_progression
        
        # Mettre à jour le statut
        if nouvelle_progression == 100:
            sous_action.statut = 'termine'
            sous_action.date_fin_reelle = datetime.utcnow().date()
        elif nouvelle_progression > 0:
            sous_action.statut = 'en_cours'
        else:
            sous_action.statut = 'a_faire'
        
        # Mettre à jour la progression du plan parent
        plan.pourcentage_realisation = plan.progression_reelle
        
        # Si toutes les sous-actions sont terminées, terminer le plan
        if all(s.pourcentage_realisation == 100 for s in plan.sous_actions):
            plan.statut = 'termine'
            plan.date_fin_reelle = datetime.utcnow().date()
            
            # Mettre à jour la recommandation associée
            if plan.recommandation:
                plan.recommandation.statut = 'termine'
                plan.recommandation.taux_avancement = 100
        
        db.session.commit()
        
        # Journaliser
        journaliser_action_audit(
            audit_id=plan.audit_id,
            action_type='maj_progression_sous_action',
            user_id=current_user.id,
            details={
                'sous_action': sous_action.description[:50],
                'ancien': ancienne_progression,
                'nouveau': nouvelle_progression
            }
        )
        
        return jsonify({
            'success': True,
            'progression_plan': plan.progression_reelle,
            'statut_plan': plan.statut
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/plan-action/<int:plan_id>/gantt')
@login_required
def gantt_plan_action(plan_id):
    """Afficher le diagramme de Gantt du plan d'action"""
    plan = PlanAction.query.get_or_404(plan_id)
    
    # Préparer les données pour le Gantt
    gantt_data = []
    
    # Ajouter le plan principal
    if plan.date_debut and plan.date_fin_prevue:
        gantt_data.append({
            'id': plan.id,
            'text': plan.nom,
            'start_date': plan.date_debut.isoformat(),
            'end_date': plan.date_fin_prevue.isoformat(),
            'progress': plan.progression_reelle / 100,
            'open': True,
            'type': 'project'
        })
    
    # Ajouter les sous-actions
    for sous_action in plan.sous_actions:
        if sous_action.date_debut and sous_action.date_fin_prevue:
            gantt_data.append({
                'id': f'sa_{sous_action.id}',
                'text': sous_action.description[:50],
                'start_date': sous_action.date_debut.isoformat(),
                'end_date': sous_action.date_fin_prevue.isoformat(),
                'progress': sous_action.pourcentage_realisation / 100,
                'parent': plan.id,
                'type': 'task'
            })
    
    return render_template('audit/gantt.html',
                         plan=plan,
                         gantt_data=gantt_data)



# ============================================================================
# ROUTES POUR LES NOTIFICATIONS
# ============================================================================

@app.route('/notifications')
@login_required
def liste_notifications():
    """Afficher les notifications de l'utilisateur"""
    notifications = Notification.query.filter_by(destinataire_id=current_user.id)\
                                     .order_by(Notification.created_at.desc())\
                                     .all()
    
    return render_template('audit/notifications.html',
                         notifications=notifications)

@app.route('/notification/<int:notification_id>/marquer-lue', methods=['POST'])
@csrf.exempt
@login_required
def marquer_notification_lue(notification_id):
    """Marquer une notification comme lue"""
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.destinataire_id != current_user.id:
        return jsonify({'success': False, 'message': 'Accès non autorisé'}), 403
    
    notification.est_lue = True
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/notifications/marquer-toutes-lues', methods=['POST'])
@csrf.exempt
@login_required
def marquer_toutes_notifications_lues():
    """Marquer toutes les notifications comme lues"""
    Notification.query.filter_by(destinataire_id=current_user.id, est_lue=False)\
                     .update({'est_lue': True})
    db.session.commit()
    
    return jsonify({'success': True})


# ============================================================================
# FONCTIONS UTILITAIRES
# ============================================================================

def journaliser_action_audit(audit_id, action_type, user_id, details=None):
    """Journaliser les actions sur les audits"""
    try:
        journal = JournalAudit(
            audit_id=audit_id,
            action=action_type,
            details=details or {},
            utilisateur_id=user_id,
            signature=current_user.username  # Signature basique
        )
        
        db.session.add(journal)
        db.session.commit()
        
        # Mettre à jour la date de modification de l'audit
        audit = Audit.query.get(audit_id)
        if audit:
            audit.updated_at = datetime.utcnow()
            db.session.commit()
        
    except Exception as e:
        print(f"❌ Erreur journalisation: {str(e)}")
        db.session.rollback()

def creer_notification(type_notification, titre, message, destinataire_id, entite_type=None, entite_id=None):
    """Créer une notification"""
    try:
        notification = Notification(
            type_notification=type_notification,
            titre=titre,
            message=message,
            destinataire_id=destinataire_id,
            entite_type=entite_type,
            entite_id=entite_id
        )
        
        db.session.add(notification)
        db.session.commit()
        
        # Envoyer un email si configuré
        envoyer_notification_email(notification)
        
    except Exception as e:
        print(f"❌ Erreur création notification: {str(e)}")
        db.session.rollback()

def envoyer_notification_email(notification):
    """Envoyer une notification par email"""
    # À implémenter selon votre configuration email
    pass

def verifier_echeances_plans():
    """Vérifier les échéances des plans d'action et créer des alertes"""
    aujourdhui = datetime.utcnow().date()
    
    # Plans dont l'échéance est dans 7 jours
    echeance_proche = aujourdhui + timedelta(days=7)
    
    plans_proches = PlanAction.query.filter(
        PlanAction.date_fin_prevue == echeance_proche,
        PlanAction.statut.in_(['en_attente', 'en_cours'])
    ).all()
    
    for plan in plans_proches:
        creer_notification(
            type_notification='echeance_proche',
            titre=f"Échéance proche pour le plan {plan.nom}",
            message=f"Le plan {plan.nom} arrive à échéance dans 7 jours",
            destinataire_id=plan.responsable_id or plan.audit.responsable_id,
            entite_type='plan_action',
            entite_id=plan.id
        )
    
    # Plans en retard
    plans_retard = PlanAction.query.filter(
        PlanAction.date_fin_prevue < aujourdhui,
        PlanAction.statut.in_(['en_attente', 'en_cours']),
        PlanAction.est_en_retard == True
    ).all()
    
    for plan in plans_retard:
        creer_notification(
            type_notification='retard',
            titre=f"Retard sur le plan {plan.nom}",
            message=f"Le plan {plan.nom} est en retard depuis {abs((aujourdhui - plan.date_fin_prevue).days)} jours",
            destinataire_id=plan.responsable_id or plan.audit.responsable_id,
            entite_type='plan_action',
            entite_id=plan.id
        )


# ============================================================================
# ROUTES POUR LA GESTION DES RECOMMANDATIONS AVANCÉES
# ============================================================================

@app.route('/recommandation/<int:recommandation_id>/ajouter-histoire', methods=['POST'])
@csrf.exempt
@login_required
def ajouter_histoire_recommandation(recommandation_id):
    """Ajouter une entrée dans l'historique de la recommandation"""
    recommandation = Recommandation.query.get_or_404(recommandation_id)
    
    action = request.form.get('action')
    details = {
        'champ': request.form.get('champ'),
        'ancienne_valeur': request.form.get('ancienne_valeur'),
        'nouvelle_valeur': request.form.get('nouvelle_valeur'),
        'commentaire': request.form.get('commentaire')
    }
    
    historique = HistoriqueRecommandation(
        recommandation_id=recommandation_id,
        action=action,
        details=details,
        utilisateur_id=current_user.id
    )
    
    db.session.add(historique)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Historique ajouté'})


@app.route('/audit/<int:audit_id>/recommandation/nouvelle', methods=['POST'])
@csrf.exempt
@login_required
def nouvelle_recommandation(audit_id):
    """Ajouter une recommandation à un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    try:
        # Récupérer les données du formulaire
        description = request.form.get('description', '').strip()
        type_recommandation = request.form.get('type_recommandation', '').strip()
        delai_str = request.form.get('delai_mise_en_oeuvre', '').strip()
        
        # VALIDATION
        if not description:
            flash('La description est requise', 'error')
            return redirect(url_for('detail_audit', id=audit_id))
        
        if not type_recommandation:
            flash('Le type de recommandation est requis', 'error')
            return redirect(url_for('detail_audit', id=audit_id))
        
        # GÉNÉRER UNE RÉFÉRENCE
        # Compter les recommandations existantes pour cet audit
        count = Recommandation.query.filter_by(audit_id=audit_id).count()
        
        # Utiliser la référence de l'audit ou créer une référence par défaut
        audit_ref = audit.reference if audit.reference else f"AUD{audit_id:04d}"
        audit_ref_clean = audit_ref.replace('AUD-', '').strip()
        
        # Générer la référence
        reference = f"REC-{audit_ref_clean}-{(count + 1):03d}"
        
        # Traiter date_echeance
        date_echeance_str = request.form.get('date_echeance')
        date_echeance = None
        
        if date_echeance_str and date_echeance_str.strip():
            try:
                date_echeance = datetime.strptime(date_echeance_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Format de date invalide', 'error')
                return redirect(url_for('detail_audit', id=audit_id))
        
        # Créer la recommandation AVEC LES CHAMPS TEXTUELS
        recommandation = Recommandation(
            reference=reference,  # IMPORTANT: ne pas oublier ce champ !
            description=description,
            type_recommandation=type_recommandation,
            delai_mise_en_oeuvre=delai_str if delai_str else None,  # TEXTE, pas numérique
            date_echeance=date_echeance,
            audit_id=audit_id,
            constatation_id=request.form.get('constatation_id') if request.form.get('constatation_id') else None,
            risque_id=request.form.get('risque_id') if request.form.get('risque_id') else None,
            responsable_id=request.form.get('responsable_id') if request.form.get('responsable_id') else None,
            created_by=current_user.id,
            # Ajouter les champs de priorité si présents dans le formulaire
            urgence=int(request.form.get('urgence', 1)),
            impact_operationnel=int(request.form.get('impact_operationnel', 1))
        )
        
        db.session.add(recommandation)
        db.session.commit()
        
        flash(f'Recommandation {reference} ajoutée avec succès', 'success')
        
    except ValueError as e:
        db.session.rollback()
        flash(f'Erreur de valeur: {str(e)}', 'error')
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur détaillée: {str(e)}")
        import traceback
        traceback.print_exc()
        flash(f'Erreur lors de l\'ajout: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/audit/<int:audit_id>/plan-action/nouveau', methods=['POST'])
@csrf.exempt
@login_required
def nouveau_plan_action(audit_id):
    """Créer un plan d'action pour un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    try:
        # 1. VALIDATION
        nom = request.form.get('nom', '').strip()
        if not nom:
            flash('Le nom du plan est requis', 'error')
            return redirect(url_for('detail_audit', id=audit_id))
        
        # 2. GÉNÉRATION DE LA RÉFÉRENCE
        import re
        import time
        
        # Compter les plans d'action existants pour cet audit
        count = PlanAction.query.filter_by(audit_id=audit_id).count()
        
        # Chercher le dernier plan pour trouver le dernier numéro
        last_plan = PlanAction.query.filter_by(audit_id=audit_id).order_by(PlanAction.id.desc()).first()
        
        if last_plan and last_plan.reference:
            # Extraire le numéro de la dernière référence
            match = re.search(r'-(\d{3,})$', last_plan.reference)
            if match:
                last_num = int(match.group(1))
                next_num = last_num + 1
            else:
                next_num = count + 1
        else:
            next_num = 1
        
        # Créer la référence de l'audit
        audit_ref = audit.reference if audit.reference else f"AUD{audit_id:04d}"
        audit_ref_clean = audit_ref.replace('AUD-', '').strip()
        
        # Générer la référence finale
        reference = f"PA-{audit_ref_clean}-{next_num:03d}"
        
        # VÉRIFIER QUE LA RÉFÉRENCE N'EXISTE PAS DÉJÀ
        while PlanAction.query.filter_by(reference=reference).first():
            next_num += 1
            reference = f"PA-{audit_ref_clean}-{next_num:03d}"
        
        print(f"📝 Référence générée pour plan d'action: {reference}")
        
        # 3. CRÉATION DU PLAN D'ACTION
        plan_action = PlanAction(
            reference=reference,  # CHAMP OBLIGATOIRE REMPLI
            nom=nom,
            description=request.form.get('description', '').strip(),
            statut='en_attente',
            pourcentage_realisation=0,
            audit_id=audit_id,
            created_by=current_user.id,
            is_archived=False
        )
        
        # 4. TRAITEMENT DES CHAMPS OPTIONNELS
        # Dates
        date_debut_str = request.form.get('date_debut')
        date_fin_prevue_str = request.form.get('date_fin_prevue')
        
        if date_debut_str:
            try:
                plan_action.date_debut = datetime.strptime(date_debut_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        if date_fin_prevue_str:
            try:
                plan_action.date_fin_prevue = datetime.strptime(date_fin_prevue_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        # IDs optionnels
        for field in ['recommandation_id', 'risque_id', 'responsable_id']:
            value = request.form.get(field)
            if value and value.strip() and value.strip().isdigit():
                setattr(plan_action, field, int(value.strip()))
        
        # Constatations (peut être une liste d'IDs séparés par des virgules)
        constatations_ids = request.form.get('constatations_ids', '')
        if constatations_ids:
            # Valider que ce sont des nombres
            ids_list = []
            for id_str in constatations_ids.split(','):
                id_str = id_str.strip()
                if id_str.isdigit():
                    ids_list.append(id_str)
            
            if ids_list:
                plan_action.constatations_ids = ','.join(ids_list)
        
        # 5. SAUVEGARDE
        db.session.add(plan_action)
        db.session.commit()
        
        flash(f'Plan d\'action {reference} créé avec succès', 'success')
        
    except ValueError as e:
        db.session.rollback()
        flash(f'Erreur de valeur: {str(e)}', 'error')
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur détaillée: {str(e)}")
        import traceback
        traceback.print_exc()
        flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/plan-action/<int:plan_id>/etape/nouvelle', methods=['POST'])
@csrf.exempt
@login_required
def nouvelle_etape_plan_action(plan_id):
    """Ajouter une étape à un plan d'action"""
    plan_action = PlanAction.query.get_or_404(plan_id)
    
    try:
        # Trouver le prochain ordre
        derniere_etape = EtapePlanAction.query.filter_by(plan_action_id=plan_id).order_by(EtapePlanAction.ordre.desc()).first()
        nouvel_ordre = (derniere_etape.ordre + 1) if derniere_etape else 1
        
        etape = EtapePlanAction(
            plan_action_id=plan_id,
            ordre=nouvel_ordre,
            description=request.form['description'],
            date_echeance=datetime.strptime(request.form['date_echeance'], '%Y-%m-%d').date() if request.form.get('date_echeance') else None,
            responsable_id=request.form.get('responsable_id') if request.form.get('responsable_id') else None
        )
        
        db.session.add(etape)
        db.session.commit()
        
        flash('Étape ajoutée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'ajout: {str(e)}', 'error')
    
    return redirect(url_for('detail_plan_action', plan_id=plan_id))

@app.route('/plan-action/<int:plan_id>')
@csrf.exempt
@login_required
def detail_plan_action(plan_id):
    """Détail d'un plan d'action avec ses étapes"""
    plan_action = PlanAction.query.get_or_404(plan_id)
    users = User.query.all()
    
    return render_template('audit/detail_plan_action.html',
                         plan_action=plan_action,
                         users=users)

@app.route('/plan-action/<int:plan_id>/modifier-statut', methods=['POST'])
@csrf.exempt
@login_required
def modifier_statut_plan_action(plan_id):
    """Modifier le statut d'un plan d'action"""
    plan_action = PlanAction.query.get_or_404(plan_id)
    nouveau_statut = request.form.get('statut')
    
    if nouveau_statut in ['en_attente', 'en_cours', 'termine', 'retarde']:
        ancien_statut = plan_action.statut
        plan_action.statut = nouveau_statut
        plan_action.updated_at = datetime.utcnow()
        
        # Si terminé, mettre à jour la date de fin réelle
        if nouveau_statut == 'termine':
            plan_action.date_fin_reelle = datetime.utcnow().date()
        
        db.session.commit()
        flash(f'Statut modifié: {ancien_statut} → {nouveau_statut}', 'success')
    else:
        flash('Statut invalide', 'error')
    
    return redirect(url_for('detail_plan_action', plan_id=plan_id))



@app.route('/etape-plan-action/<int:etape_id>/modifier-statut', methods=['POST'])
@csrf.exempt
@login_required
def modifier_statut_etape_plan_action(etape_id):
    """Modifier le statut d'une étape de plan d'action"""
    etape = EtapePlanAction.query.get_or_404(etape_id)
    nouveau_statut = request.form.get('statut')
    
    if nouveau_statut in ['a_faire', 'en_cours', 'termine', 'retarde']:
        etape.statut = nouveau_statut
        etape.updated_at = datetime.utcnow()
        
        # Recalculer le pourcentage de réalisation du plan
        plan = etape.plan_action
        etapes = plan.etapes
        if etapes:
            etapes_terminees = len([e for e in etapes if e.statut == 'termine'])
            plan.pourcentage_realisation = int((etapes_terminees / len(etapes)) * 100)
        
        db.session.commit()
        flash(f'Statut de l\'étape modifié', 'success')
    else:
        flash('Statut invalide', 'error')
    
    return redirect(url_for('detail_plan_action', plan_id=etape.plan_action_id))

# ============================================================================
# ROUTES POUR LES RISQUES ET PLANS D'ACTION
# ============================================================================

@app.route('/risque/<int:risque_id>/plans-action')
@csrf.exempt
@login_required
def plans_action_risque(risque_id):
    """Liste des plans d'action liés à un risque"""
    risque = Risque.query.get_or_404(risque_id)
    plans_action = PlanAction.query.filter_by(risque_id=risque_id).all()
    
    return render_template('audit/plans_action_risque.html',
                         risque=risque,
                         plans_action=plans_action)

@app.route('/questionnaire/<int:id>/changer-statut', methods=['POST'])
@csrf.exempt
@login_required
def changer_statut_questionnaire(id):
    """Changer le statut actif/inactif d'un questionnaire"""
    questionnaire = Questionnaire.query.get_or_404(id)
    
    # Vérifier les permissions
    if not current_user.has_permission('can_manage_questionnaires'):
        flash('Vous n\'avez pas les permissions pour modifier ce questionnaire', 'error')
        return redirect(url_for('liste_questionnaires'))
    
    # Inverser le statut
    questionnaire.est_actif = not questionnaire.est_actif
    db.session.commit()
    
    status = 'activé' if questionnaire.est_actif else 'désactivé'
    flash(f'Questionnaire {status} avec succès', 'success')
    return redirect(url_for('liste_questionnaires'))

@app.route('/risque/<int:risque_id>/plan-action/nouveau', methods=['GET', 'POST'])
@csrf.exempt
@login_required
def nouveau_plan_action_risque(risque_id):
    """Créer un plan d'action directement lié à un risque"""
    risque = Risque.query.get_or_404(risque_id)
    form = PlanActionForm()
    
    # Préparer les choix
    form.responsable_id.choices = [(0, 'Sélectionnez un responsable')] + [(u.id, u.username) for u in User.query.all()]
    
    if form.validate_on_submit():
        try:
            plan_action = PlanAction(
                nom=form.nom.data,
                description=form.description.data,
                date_debut=form.date_debut.data,
                date_fin_prevue=form.date_fin_prevue.data,
                risque_id=risque_id,
                responsable_id=form.responsable_id.data if form.responsable_id.data and form.responsable_id.data != 0 else None,
                created_by=current_user.id
            )
            
            db.session.add(plan_action)
            db.session.commit()
            
            flash('Plan d\'action créé avec succès pour le risque', 'success')
            return redirect(url_for('plans_action_risque', risque_id=risque_id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    return render_template('audit/form_plan_action_risque.html', form=form, risque=risque)

# ============================================================================
# ROUTES API POUR LES DONNÉES DYNAMIQUES
# ============================================================================

@app.route('/api/audit/<int:audit_id>/constatations')
@csrf.exempt
@login_required
def api_constatations_audit(audit_id):
    """API pour récupérer les constatations d'un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    constatations = []
    for constat in audit.constatations:
        constatations.append({
            'id': constat.id,
            'reference': constat.reference,
            'description': constat.description,
            'type': constat.type_constatation,
            'gravite': constat.gravite
        })
    
    return jsonify(constatations)

@app.route('/api/risques/actifs')
@login_required
def api_risques_actifs():
    """API pour récupérer les risques actifs"""
    risques = Risque.query.filter_by(is_archived=False).all()
    
    risques_data = []
    for risque in risques:
        risques_data.append({
            'id': risque.id,
            'reference': risque.reference,
            'intitule': risque.intitule,
            'categorie': risque.categorie
        })
    
    return jsonify(risques_data)

# ============================================================================
# ROUTES D'EXPORT POUR AUDIT
# ============================================================================
@app.route('/audit/<int:audit_id>/export/rapport-pdf')
@login_required
def export_rapport_audit_pdf(audit_id):
    """Exporter le rapport d'audit en PDF"""
    try:
        audit = Audit.query.get_or_404(audit_id)
        
        # Générer le rapport d'audit directement
        rapport = {
            'audit': audit,
            'constatations': [],
            'recommandations': [],
            'plans_action': [],
            'statistiques': {
                'total_constatations': len(audit.constatations),
                'constatations_par_type': {},
                'recommandations_par_statut': {},
                'plans_action_actifs': len([p for p in audit.plans_action if p.statut != 'termine'])
            }
        }
        
        # Compiler les constatations
        for constat in audit.constatations:
            rapport['constatations'].append({
                'reference': constat.reference,
                'description': constat.description,
                'type': constat.type_constatation,
                'gravite': constat.gravite,
                'processus_concerne': constat.processus_concerne
            })
            
            # Statistiques par type
            if constat.type_constatation not in rapport['statistiques']['constatations_par_type']:
                rapport['statistiques']['constatations_par_type'][constat.type_constatation] = 0
            rapport['statistiques']['constatations_par_type'][constat.type_constatation] += 1
        
        # Compiler les recommandations
        for recommandation in audit.recommandations:
            rapport['recommandations'].append({
                'description': recommandation.description,
                'type': recommandation.type_recommandation,
                'statut': recommandation.statut,
                'date_echeance': recommandation.date_echeance.strftime('%d/%m/%Y') if recommandation.date_echeance else None
            })
            
            # Statistiques par statut
            if recommandation.statut not in rapport['statistiques']['recommandations_par_statut']:
                rapport['statistiques']['recommandations_par_statut'][recommandation.statut] = 0
            rapport['statistiques']['recommandations_par_statut'][recommandation.statut] += 1
        
        # Compiler les plans d'action
        for plan in audit.plans_action:
            rapport['plans_action'].append({
                'nom': plan.nom,
                'description': plan.description,
                'statut': plan.statut,
                'dates': {
                    'debut': plan.date_debut.strftime('%d/%m/%Y') if plan.date_debut else None,
                    'fin_prevue': plan.date_fin_prevue.strftime('%d/%m/%Y') if plan.date_fin_prevue else None
                }
            })
        
        # Vérifier si WeasyPrint est disponible
        try:
            from weasyprint import HTML
        except ImportError:
            # Alternative avec reportlab si weasyprint n'est pas disponible
            try:
                from reportlab.lib.pagesizes import letter
                from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib.units import inch
                from reportlab.lib import colors
                from io import BytesIO
                
                buffer = BytesIO()
                doc = SimpleDocTemplate(buffer, pagesize=letter)
                story = []
                styles = getSampleStyleSheet()
                
                # Titre
                title_style = ParagraphStyle(
                    'CustomTitle',
                    parent=styles['Heading1'],
                    fontSize=16,
                    spaceAfter=30
                )
                story.append(Paragraph(f"Rapport d'Audit - {audit.reference}", title_style))
                story.append(Paragraph(f"Titre: {audit.titre}", styles['Normal']))
                story.append(Spacer(1, 12))
                
                # Informations générales
                story.append(Paragraph("Informations Générales", styles['Heading2']))
                
                info_data = [
                    ['Référence', audit.reference],
                    ['Type', audit.type_audit],
                    ['Statut', audit.statut],
                    ['Responsable', audit.responsable.username if audit.responsable else 'Non assigné'],
                    ['Dates', f"{audit.date_debut_prevue.strftime('%d/%m/%Y') if audit.date_debut_prevue else 'N/A'} - {audit.date_fin_prevue.strftime('%d/%m/%Y') if audit.date_fin_prevue else 'N/A'}"],
                ]
                
                info_table = Table(info_data, colWidths=[2*inch, 4*inch])
                info_table.setStyle(TableStyle([
                    ('GRID', (0,0), (-1,-1), 1, colors.black),
                    ('BACKGROUND', (0,0), (0,-1), colors.lightgrey),
                ]))
                story.append(info_table)
                story.append(Spacer(1, 20))
                
                # Statistiques
                story.append(Paragraph("Statistiques", styles['Heading2']))
                
                stats_data = [
                    ['Constatations', str(rapport['statistiques']['total_constatations'])],
                    ['Recommandations', str(len(rapport['recommandations']))],
                    ['Plans d\'action', str(len(rapport['plans_action']))],
                    ['Plans actifs', str(rapport['statistiques']['plans_action_actifs'])]
                ]
                
                stats_table = Table(stats_data, colWidths=[3*inch, 3*inch])
                stats_table.setStyle(TableStyle([
                    ('GRID', (0,0), (-1,-1), 1, colors.black),
                    ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
                ]))
                story.append(stats_table)
                story.append(Spacer(1, 20))
                
                # Constatations
                if rapport['constatations']:
                    story.append(Paragraph("Constatations", styles['Heading2']))
                    constat_data = [['Réf.', 'Description', 'Type', 'Gravité']]
                    for constat in rapport['constatations']:
                        constat_data.append([
                            constat['reference'],
                            constat['description'][:100] + '...' if len(constat['description']) > 100 else constat['description'],
                            constat['type'],
                            constat['gravite']
                        ])
                    
                    constat_table = Table(constat_data, colWidths=[0.8*inch, 3.5*inch, inch, inch])
                    constat_table.setStyle(TableStyle([
                        ('GRID', (0,0), (-1,-1), 1, colors.black),
                        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
                    ]))
                    story.append(constat_table)
                    story.append(Spacer(1, 20))
                
                # Recommandations
                if rapport['recommandations']:
                    story.append(Paragraph("Recommandations", styles['Heading2']))
                    reco_data = [['Description', 'Type', 'Statut', 'Échéance']]
                    for reco in rapport['recommandations']:
                        reco_data.append([
                            reco['description'][:80] + '...' if len(reco['description']) > 80 else reco['description'],
                            reco['type'],
                            reco['statut'],
                            reco['date_echeance'] or 'N/A'
                        ])
                    
                    reco_table = Table(reco_data, colWidths=[3*inch, inch, inch, inch])
                    reco_table.setStyle(TableStyle([
                        ('GRID', (0,0), (-1,-1), 1, colors.black),
                        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
                    ]))
                    story.append(reco_table)
                
                # Pied de page
                story.append(Spacer(1, 20))
                story.append(Paragraph(f"Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}", 
                                      ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, alignment=1)))
                
                doc.build(story)
                buffer.seek(0)
                
                # UTILISER Response DE FLASK - CORRECTION ICI
                response = Response(
                    buffer.getvalue(),
                    mimetype='application/pdf',
                    headers={
                        'Content-Disposition': f'attachment; filename=rapport_audit_{audit.reference}_{datetime.now().strftime("%Y%m%d")}.pdf'
                    }
                )
                return response
                
            except ImportError:
                flash('Export PDF non disponible. Les modules WeasyPrint et ReportLab ne sont pas installés.', 'error')
                return redirect(url_for('detail_audit', id=audit_id))
        
        # Utiliser WeasyPrint si disponible
        import tempfile
        import os
        
        # Générer le HTML pour l'export WeasyPrint
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Rapport d'Audit - {audit.reference}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; line-height: 1.6; }}
                .header {{ text-align: center; border-bottom: 2px solid #333; padding-bottom: 10px; margin-bottom: 20px; }}
                .section {{ margin-bottom: 30px; page-break-inside: avoid; }}
                .section-title {{ background: #f8f9fa; padding: 10px; border-left: 4px solid #007bff; margin-bottom: 15px; }}
                .info-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; margin-bottom: 20px; }}
                .info-card {{ border: 1px solid #ddd; padding: 15px; border-radius: 5px; }}
                .stat-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin-bottom: 20px; }}
                .stat-card {{ border: 1px solid #ddd; padding: 15px; text-align: center; border-radius: 5px; }}
                .constatation {{ border: 1px solid #ddd; padding: 15px; margin-bottom: 10px; border-radius: 5px; page-break-inside: avoid; }}
                .badge {{ display: inline-block; padding: 3px 8px; border-radius: 12px; font-size: 12px; font-weight: bold; margin: 2px; }}
                .badge-success {{ background: #d4edda; color: #155724; }}
                .badge-warning {{ background: #fff3cd; color: #856404; }}
                .badge-danger {{ background: #f8d7da; color: #721c24; }}
                .badge-info {{ background: #d1ecf1; color: #0c5460; }}
                table {{ width: 100%; border-collapse: collapse; margin-bottom: 20px; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
                tr:nth-child(even) {{ background-color: #f9f9f9; }}
                .footer {{ margin-top: 30px; padding-top: 10px; border-top: 1px solid #ddd; text-align: center; font-size: 0.8em; color: #666; }}
                @media print {{
                    .no-print {{ display: none; }}
                    body {{ margin: 0; padding: 10px; }}
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Rapport d'Audit - {audit.reference}</h1>
                <h2>{audit.titre}</h2>
                <p>Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}</p>
            </div>
            
            <div class="section">
                <h3 class="section-title">Informations Générales</h3>
                <div class="info-grid">
                    <div class="info-card">
                        <p><strong>Type d'audit:</strong> {audit.type_audit or 'Non spécifié'}</p>
                        <p><strong>Statut:</strong> {audit.statut or 'Non spécifié'}</p>
                    </div>
                    <div class="info-card">
                        <p><strong>Dates:</strong> {audit.date_debut_prevue.strftime('%d/%m/%Y') if audit.date_debut_prevue else 'Non définie'} - {audit.date_fin_prevue.strftime('%d/%m/%Y') if audit.date_fin_prevue else 'Non définie'}</p>
                        <p><strong>Responsable:</strong> {audit.responsable.username if audit.responsable else 'Non assigné'}</p>
                    </div>
                </div>
            </div>
            
            <div class="section">
                <h3 class="section-title">Statistiques</h3>
                <div class="stat-grid">
                    <div class="stat-card">
                        <h4>{rapport['statistiques']['total_constatations']}</h4>
                        <p>Constatations</p>
                    </div>
                    <div class="stat-card">
                        <h4>{len(rapport['recommandations'])}</h4>
                        <p>Recommandations</p>
                    </div>
                    <div class="stat-card">
                        <h4>{len(rapport['plans_action'])}</h4>
                        <p>Plans d'action</p>
                    </div>
                    <div class="stat-card">
                        <h4>{rapport['statistiques']['plans_action_actifs']}</h4>
                        <p>Plans actifs</p>
                    </div>
                </div>
            </div>
        """
        
        # Ajouter les constatations si elles existent
        if rapport['constatations']:
            html_content += """
            <div class="section">
                <h3 class="section-title">Constatations</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Référence</th>
                            <th>Description</th>
                            <th>Type</th>
                            <th>Gravité</th>
                            <th>Processus</th>
                        </tr>
                    </thead>
                    <tbody>
            """
            
            for c in rapport['constatations']:
                html_content += f"""
                        <tr>
                            <td>{c['reference'] or 'N/A'}</td>
                            <td>{c['description'][:150] + '...' if len(c['description']) > 150 else c['description']}</td>
                            <td>{c['type'] or 'N/A'}</td>
                            <td>{c['gravite'] or 'N/A'}</td>
                            <td>{c['processus_concerne'] or 'Non spécifié'}</td>
                        </tr>
                """
            
            html_content += """
                    </tbody>
                </table>
            </div>
            """
        
        # Ajouter les recommandations si elles existent
        if rapport['recommandations']:
            html_content += """
            <div class="section">
                <h3 class="section-title">Recommandations</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Description</th>
                            <th>Type</th>
                            <th>Statut</th>
                            <th>Échéance</th>
                        </tr>
                    </thead>
                    <tbody>
            """
            
            for r in rapport['recommandations']:
                # Déterminer la couleur du badge selon le statut
                badge_class = 'badge-info'
                if r['statut'] == 'termine':
                    badge_class = 'badge-success'
                elif r['statut'] == 'en_cours':
                    badge_class = 'badge-warning'
                elif r['statut'] == 'retarde':
                    badge_class = 'badge-danger'
                
                html_content += f"""
                        <tr>
                            <td>{r['description'][:100] + '...' if len(r['description']) > 100 else r['description']}</td>
                            <td>{r['type'] or 'N/A'}</td>
                            <td><span class="badge {badge_class}">{r['statut'] or 'N/A'}</span></td>
                            <td>{r['date_echeance'] or 'Non définie'}</td>
                        </tr>
                """
            
            html_content += """
                    </tbody>
                </table>
            </div>
            """
        
        # Ajouter les plans d'action si ils existent
        if rapport['plans_action']:
            html_content += """
            <div class="section">
                <h3 class="section-title">Plans d'Action</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Nom</th>
                            <th>Description</th>
                            <th>Statut</th>
                            <th>Dates</th>
                        </tr>
                    </thead>
                    <tbody>
            """
            
            for p in rapport['plans_action']:
                html_content += f"""
                        <tr>
                            <td>{p['nom'] or 'N/A'}</td>
                            <td>{p['description'][:80] + '...' if len(p['description']) > 80 else p['description']}</td>
                            <td>{p['statut'] or 'N/A'}</td>
                            <td>{p['dates']['debut'] or 'N/A'} - {p['dates']['fin_prevue'] or 'N/A'}</td>
                        </tr>
                """
            
            html_content += """
                    </tbody>
                </table>
            </div>
            """
        
        # Fermer le HTML
        html_content += """
            <div class="footer">
                <p>Document généré automatiquement par le système de gestion des audits</p>
                <p>Pour toute question, contactez l'équipe d'audit interne</p>
            </div>
        </body>
        </html>
        """
        
        # Créer un fichier temporaire pour le PDF
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
            HTML(string=html_content).write_pdf(f.name)
            
            # Lire le fichier PDF
            with open(f.name, 'rb') as pdf_file:
                pdf_data = pdf_file.read()
            
            # Supprimer le fichier temporaire
            os.unlink(f.name)
        
        # Retourner le PDF - UTILISER Response DE FLASK
        response = Response(pdf_data, mimetype='application/pdf')
        response.headers['Content-Disposition'] = f'attachment; filename=rapport_audit_{audit.reference}_{datetime.now().strftime("%Y%m%d")}.pdf'
        return response
        
    except Exception as e:
        flash(f'Erreur lors de l\'export PDF: {str(e)}', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
# ============================================================================
# ROUTES POUR L'ANALYSE IA
# ============================================================================
@app.route('/audit/<int:audit_id>/analyse-ia/resultat/<int:analyse_id>')
@login_required
def resultat_analyse_ia(audit_id, analyse_id):
    """Afficher les résultats de l'analyse IA"""
    audit = Audit.query.get_or_404(audit_id)
    
    # Récupérer l'analyse depuis la base de données
    # Note: Vous devez créer un modèle AnalyseIA si vous voulez sauvegarder les résultats
    # analyse = AnalyseIA.query.get_or_404(analyse_id)
    
    # Pour l'instant, générer un résultat fictif
    resultat = {
        'id': analyse_id,
        'audit_id': audit_id,
        'date_analyse': datetime.utcnow(),
        'recommandations_ia': [
            {
                'titre': 'Amélioration des procédures documentaires',
                'description': 'L\'IA suggère de formaliser les procédures manquantes pour 3 constatations',
                'priorite': 'haute',
                'score_confiance': 85
            },
            {
                'titre': 'Mise en place de contrôles automatiques',
                'description': 'Automatiser les contrôles pour réduire les erreurs humaines',
                'priorite': 'moyenne',
                'score_confiance': 78
            }
        ],
        'causes_racines': [
            {
                'cause': 'Absence de procédures formalisées',
                'frequence': 3,
                'impact': 'élevé'
            },
            {
                'cause': 'Manque de formation du personnel',
                'frequence': 2,
                'impact': 'moyen'
            }
        ],
        'statistiques': {
            'nb_recommandations_suggerees': 5,
            'nb_causes_identifiees': 3,
            'score_global': 72,
            'temps_analyse': '2.5 secondes'
        }
    }
    
    return render_template('audit/resultat_analyse_ia.html',
                         audit=audit,
                         resultat=resultat)


def lancer_analyse_ia(audit_id, form):
    """Fonction pour lancer l'analyse IA"""
    # Simuler une analyse IA
    import time
    time.sleep(2)  # Simulation du temps d'analyse
    
    # Générer des résultats fictifs
    resultat = {
        'id': int(time.time()),  # ID unique basé sur le timestamp
        'recommandations': [
            {
                'id': 1,
                'titre': 'Analyse des causes racines',
                'contenu': 'L\'IA a identifié 3 causes racines principales',
                'type': 'causes_racines',
                'score_confiance': 85
            },
            {
                'id': 2,
                'titre': 'Recommandations prioritaires',
                'contenu': '5 recommandations générées automatiquement',
                'type': 'recommandations',
                'score_confiance': 78
            }
        ]
    }
    
    return resultat


def sauvegarder_analyse_ia(audit_id, resultat, user_id):
    """Sauvegarder les résultats de l'analyse IA"""
    # À implémenter si vous voulez sauvegarder les résultats
    # analyse = AnalyseIA(audit_id=audit_id, resultat=resultat, created_by=user_id)
    # db.session.add(analyse)
    # db.session.commit()
    pass




@app.route('/audit/<int:audit_id>/analyse-ia', methods=['GET', 'POST'])
@login_required
def analyse_ia_audit(audit_id):
    """Lancer une analyse IA sur l'audit"""
    audit = Audit.query.get_or_404(audit_id)
    form = AnalyseIAForm()
    
    if form.validate_on_submit():
        try:
            # Lancer l'analyse IA
            analyse_resultat = lancer_analyse_ia(audit_id, form)
            
            # Sauvegarder le résultat de l'analyse
            sauvegarder_analyse_ia(audit_id, analyse_resultat, current_user.id)
            
            flash('Analyse IA terminée avec succès !', 'success')
            return redirect(url_for('resultat_analyse_ia', audit_id=audit_id, analyse_id=analyse_resultat.get('id')))
            
        except Exception as e:
            flash(f'Erreur lors de l\'analyse IA: {str(e)}', 'error')
    
    return render_template('audit/analyse_ia.html', 
                         audit=audit, 
                         form=form)



# ============================================================================
# ROUTES POUR LES CHECKLISTS D'AUDIT
# ============================================================================

@app.route('/audit/checklist', methods=['GET', 'POST'])
@login_required
def checklist_audit():
    """Sélectionner et appliquer une checklist d'audit"""
    form = ChecklistAuditForm()
    
    if form.validate_on_submit():
        type_checklist = form.type_checklist.data
        appliquer_template = form.appliquer_template.data
        
        # Appliquer la checklist
        # À implémenter selon vos besoins
        
        flash(f'Checklist {type_checklist} appliquée', 'success')
        return redirect(url_for('liste_audits'))
    
    return render_template('audit/checklist.html', form=form)


# ============================================================================
# ROUTES DE DEBUG ET TESTS
# ============================================================================

@app.route('/debug/risques')
@login_required
def debug_risques():
    """Page de debug pour vérifier les risques"""
    if current_user.role != 'admin':
        flash('Accès réservé aux administrateurs', 'error')
        return redirect(url_for('dashboard'))
    
    # Tous les risques
    tous_risques = Risque.query.order_by(Risque.id.desc()).all()
    
    # Risques visibles pour l'utilisateur courant
    risques_visibles = Risque.query.filter_by(is_archived=False).all()
    
    # Statistiques
    stats = {
        'total': len(tous_risques),
        'archives': len([r for r in tous_risques if r.is_archived]),
        'actifs': len([r for r in tous_risques if not r.is_archived]),
        'avec_evaluations': len([r for r in tous_risques if r.evaluations]),
        'sans_evaluations': len([r for r in tous_risques if not r.evaluations]),
        'visibles': len(risques_visibles)
    }
    
    return render_template('debug/risques.html',
                         tous_risques=tous_risques,
                         risques_visibles=risques_visibles,
                         stats=stats,
                         current_user=current_user)

# ============================================================================
# CORRECTION DE LA ROUTE PLANS_ACTION_AUDIT (alias pour compatibilité)
# ============================================================================



@app.route('/plans_action', endpoint='plans_action_audit')
@csrf.exempt
@login_required
def plans_action_audit():
    """Route alias pour la compatibilité avec les templates existants"""
    return redirect(url_for('liste_plans_action'))


# Routes pour les sous-étapes
@app.route('/etape/<int:etape_id>/sous-etape/ajouter', methods=['POST'])
@login_required
def ajouter_sous_etape(etape_id):
    etape = EtapeProcessus.query.get_or_404(etape_id)
    
    # Validation de l'ordre
    ordre = int(request.form['ordre'])
    sous_etape_existante = SousEtapeProcessus.query.filter_by(etape_id=etape_id, ordre=ordre).first()
    if sous_etape_existante:
        flash('Une sous-étape avec cet ordre existe déjà', 'error')
        return redirect(url_for('detail_processus', id=etape.processus_id))
    
    sous_etape = SousEtapeProcessus(
        etape_id=etape_id,
        ordre=ordre,
        nom=request.form['nom'],
        description=request.form.get('description'),
        responsable_id=request.form.get('responsable_id') or None,
        duree_estimee=request.form.get('duree_estimee'),
        inputs=request.form.get('inputs'),
        outputs=request.form.get('outputs')
    )
    
    db.session.add(sous_etape)
    db.session.commit()
    
    # Synchronisation automatique
    synchroniser_processus_apres_modification(etape.processus_id, 'ajout_sous_etape', current_user.id)
    
    flash('Sous-étape ajoutée avec succès', 'success')
    return redirect(url_for('detail_processus', id=etape.processus_id))

@app.route('/sous-etape/<int:id>/modifier', methods=['POST'])
@login_required
def modifier_sous_etape(id):
    sous_etape = SousEtapeProcessus.query.get_or_404(id)
    
    # Vérifier si l'ordre a changé
    nouvel_ordre = int(request.form['ordre'])
    if nouvel_ordre != sous_etape.ordre:
        ordre_existant = SousEtapeProcessus.query.filter_by(
            etape_id=sous_etape.etape_id, 
            ordre=nouvel_ordre
        ).first()
        if ordre_existant and ordre_existant.id != sous_etape.id:
            flash('Une sous-étape avec cet ordre existe déjà', 'error')
            return redirect(url_for('detail_processus', id=sous_etape.etape.processus_id))
    
    sous_etape.ordre = nouvel_ordre
    sous_etape.nom = request.form['nom']
    sous_etape.description = request.form.get('description')
    sous_etape.responsable_id = request.form.get('responsable_id') or None
    sous_etape.duree_estimee = request.form.get('duree_estimee')
    sous_etape.inputs = request.form.get('inputs')
    sous_etape.outputs = request.form.get('outputs')
    
    db.session.commit()
    
    # Synchronisation automatique
    synchroniser_processus_apres_modification(sous_etape.etape.processus_id, 'modification_sous_etape', current_user.id)
    
    flash('Sous-étape modifiée avec succès', 'success')
    return redirect(url_for('detail_processus', id=sous_etape.etape.processus_id))

@app.route('/sous-etape/<int:id>/supprimer', methods=['POST'])
@login_required
def supprimer_sous_etape(id):
    sous_etape = SousEtapeProcessus.query.get_or_404(id)
    processus_id = sous_etape.etape.processus_id
    
    db.session.delete(sous_etape)
    db.session.commit()
    
    # Synchronisation automatique
    synchroniser_processus_apres_modification(processus_id, 'suppression_sous_etape', current_user.id)
    
    flash('Sous-étape supprimée avec succès', 'success')
    return redirect(url_for('detail_processus', id=processus_id))

# ============================================================================
# ROUTES POUR LES MODALS - CORRECTION DES NOMS
# ============================================================================

@app.route('/processus/<int:processus_id>/zone-risque/ajouter', methods=['POST'])
@login_required
def ajouter_zone_risque_processus(processus_id):
    """Ajouter une zone de risque au processus"""
    processus = Processus.query.get_or_404(processus_id)
    
    try:
        zone_risque = ZoneRisqueProcessus(
            processus_id=processus_id,
            nom=request.form['nom'],
            description=request.form.get('description', ''),
            type_risque=request.form.get('type_risque', 'operationnel'),
            niveau_risque=request.form.get('niveau_risque', 'moyen'),
            impact=request.form.get('impact', ''),
            mesures_controle=request.form.get('mesures_controle', ''),
            responsable_id=request.form.get('responsable_id') or None
        )
        
        db.session.add(zone_risque)
        db.session.commit()
        flash('Zone de risque ajoutée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'ajout de la zone de risque: {str(e)}', 'error')
    
    return redirect(url_for('detail_processus', id=processus_id))

@app.route('/processus/<int:processus_id>/controle/ajouter', methods=['POST'])
@login_required
def ajouter_controle_processus(processus_id):
    """Ajouter un contrôle au processus"""
    processus = Processus.query.get_or_404(processus_id)
    
    try:
        controle = ControleProcessus(
            processus_id=processus_id,
            nom=request.form['nom'],
            description=request.form.get('description', ''),
            type_controle=request.form.get('type_controle', 'preventif'),
            frequence=request.form.get('frequence', 'permanent'),
            etape_id=request.form.get('etape_id') or None,
            responsable_id=request.form.get('responsable_id') or None,
            statut=request.form.get('statut', 'actif')
        )
        
        db.session.add(controle)
        db.session.commit()
        flash('Contrôle ajouté avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'ajout du contrôle: {str(e)}', 'error')
    
    return redirect(url_for('detail_processus', id=processus_id))

@app.route('/processus/<int:processus_id>/etape/ajouter', methods=['POST'])
@login_required
def ajouter_etape_processus(processus_id):
    """Ajouter une étape au processus AVEC SYNCHRONISATION ORGANIGRAMME"""
    processus = Processus.query.get_or_404(processus_id)
    
    try:
        # Validation de l'ordre
        ordre = int(request.form.get('ordre', 1))
        
        # Vérifier si l'ordre existe déjà
        etape_existante = EtapeProcessus.query.filter_by(
            processus_id=processus_id, 
            ordre=ordre
        ).first()
        
        if etape_existante:
            flash('Une étape avec cet ordre existe déjà', 'error')
            return redirect(url_for('detail_processus', id=processus_id))
        
        # Calculer la position automatique pour l'organigramme
        etapes_existantes = EtapeProcessus.query.filter_by(processus_id=processus_id).count()
        position_x = (etapes_existantes * 250) % 1200
        position_y = 100 + ((etapes_existantes // 5) * 150)
        
        etape = EtapeProcessus(
            processus_id=processus_id,
            ordre=ordre,
            nom=request.form['nom'],
            description=request.form.get('description', ''),
            type_etape=request.form.get('type_etape', 'action'),
            responsable_id=request.form.get('responsable_id') or None,
            duree_estimee=request.form.get('duree_estimee', ''),
            inputs=request.form.get('inputs', ''),
            outputs=request.form.get('outputs', ''),
            # POSITIONS POUR L'ORGANIGRAMME FLUIDE
            position_x=position_x,
            position_y=position_y,
            couleur=request.form.get('couleur', '#007bff')
        )
        
        db.session.add(etape)
        db.session.flush()  # Pour obtenir l'ID
        
        # 🔥 SYNCHRONISATION AUTOMATIQUE AVEC L'ORGANIGRAMME
        synchroniser_etape_organigramme(etape.id, 'creation_formulaire', current_user.id)
        
        db.session.commit()
        
        flash('Étape ajoutée avec succès et synchronisée avec l\'organigramme', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'ajout de l\'étape: {str(e)}', 'error')
    
    return redirect(url_for('detail_processus', id=processus_id))
# ============================================================================
# ROUTES API CRITIQUES MANQUANTES POUR L'ORGANIGRAMME
# ============================================================================

@app.route('/api/etape/<int:etape_id>', methods=['PUT'])
@login_required
def api_modifier_etape_complete(etape_id):
    """API pour modifier une étape - VERSION CORRIGÉE"""
    try:
        print(f"🔄 Modification étape {etape_id}")
        
        # Récupérer les données JSON
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'Données JSON manquantes'}), 400
        
        # Récupérer l'étape
        etape = EtapeProcessus.query.get_or_404(etape_id)
        
        # Mettre à jour les champs de base
        if 'nom' in data:
            etape.nom = data['nom']
        if 'description' in data:
            etape.description = data['description']
        if 'type_etape' in data:
            etape.type_etape = data['type_etape']
        if 'couleur' in data:
            etape.couleur = data['couleur']
        
        # Mettre à jour la position si fournie
        if 'position_x' in data:
            try:
                etape.position_x = int(data['position_x'])
            except (ValueError, TypeError):
                return jsonify({'success': False, 'error': 'Position X invalide'}), 400
                
        if 'position_y' in data:
            try:
                etape.position_y = int(data['position_y'])
            except (ValueError, TypeError):
                return jsonify({'success': False, 'error': 'Position Y invalide'}), 400
        
        # Gérer le responsable
        if 'responsable_id' in data:
            responsable_id = data['responsable_id']
            if responsable_id and responsable_id != 0:
                etape.responsable_id = int(responsable_id)
            else:
                etape.responsable_id = None
        
        etape.updated_at = datetime.utcnow()
        db.session.commit()
        
        print(f"✅ Étape {etape_id} modifiée avec succès")
        
        # Synchronisation automatique
        synchroniser_organigramme_complet(etape.processus_id)
        
        return jsonify({
            'success': True,
            'etape': {
                'id': etape.id,
                'nom': etape.nom,
                'type_etape': etape.type_etape,
                'position_x': etape.position_x,
                'position_y': etape.position_y,
                'couleur': etape.couleur
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur modification étape {etape_id}: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

    
@app.route('/api/lien/<int:lien_id>', methods=['PUT'])
@login_required
def api_modifier_lien(lien_id):
    """Modifier un lien existant - CORRIGÉE"""
    try:
        lien = LienProcessus.query.get_or_404(lien_id)
        data = request.get_json()
        
        print(f"🔗 Modification lien {lien_id}:", data)
        
        if 'type' in data:
            lien.type_lien = data['type']
        if 'label' in data:
            lien.label = data['label']
        
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500



# ============================================================================
# FONCTIONS DE SYNCHRONISATION RENFORCÉES
# ============================================================================

def synchroniser_organigramme_complet(processus_id):
    """Synchronise complètement l'organigramme - VERSION RENFORCÉE"""
    try:
        processus = Processus.query.get(processus_id)
        if not processus:
            print(f"❌ Processus {processus_id} non trouvé")
            return False
        
        print(f"🔄 SYNCHRONISATION COMPLÈTE processus {processus_id}")
        
        # Compter les éléments
        total_etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).count()
        etapes_avec_position = EtapeProcessus.query.filter_by(
            processus_id=processus_id
        ).filter(
            EtapeProcessus.position_x.isnot(None),
            EtapeProcessus.position_y.isnot(None)
        ).count()
        
        total_liens = LienProcessus.query.filter_by(processus_id=processus_id).count()
        
        # Mettre à jour les indicateurs
        processus.nb_etapes = total_etapes
        processus.nb_liens = total_liens
        processus.derniere_sync_organigramme = datetime.utcnow()
        processus.a_besoin_sync = False
        processus.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        print(f"✅ SYNCHRONISATION RÉUSSIE: {etapes_avec_position}/{total_etapes} étapes positionnées, {total_liens} liens")
        return True
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ ERREUR SYNCHRONISATION processus {processus_id}: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def forcer_synchronisation_organigramme(processus_id):
    """Force la synchronisation de l'organigramme"""
    try:
        processus = Processus.query.get(processus_id)
        if processus:
            # Marquer comme nécessitant synchronisation
            processus.a_besoin_sync = True
            processus.updated_at = datetime.utcnow()
            db.session.commit()
            
            # Lancer la synchronisation
            return synchroniser_organigramme_complet(processus_id)
        return False
    except Exception as e:
        print(f"❌ Erreur forçage synchronisation: {e}")
        return False

@app.route('/zone-risque/<int:id>/modifier', methods=['POST'])
@login_required
def modifier_zone_risque(id):
    zone_risque = ZoneRisqueProcessus.query.get_or_404(id)
    
    zone_risque.nom = request.form['nom']
    zone_risque.description = request.form.get('description')
    zone_risque.type_risque = request.form['type_risque']
    zone_risque.niveau_risque = request.form['niveau_risque']
    zone_risque.impact = request.form.get('impact')
    zone_risque.mesures_controle = request.form.get('mesures_controle')
    zone_risque.responsable_id = request.form.get('responsable_id') or None
    
    db.session.commit()
    
    # Synchronisation automatique
    synchroniser_processus_apres_modification(zone_risque.processus_id, 'modification_zone_risque', current_user.id)
    
    flash('Zone de risque modifiée avec succès', 'success')
    return redirect(url_for('detail_processus', id=zone_risque.processus_id))

@app.route('/zone-risque/<int:id>/supprimer', methods=['POST'])
@login_required
def supprimer_zone_risque(id):
    zone_risque = ZoneRisqueProcessus.query.get_or_404(id)
    processus_id = zone_risque.processus_id
    
    db.session.delete(zone_risque)
    db.session.commit()
    
    # Synchronisation automatique
    synchroniser_processus_apres_modification(processus_id, 'suppression_zone_risque', current_user.id)
    
    flash('Zone de risque supprimée avec succès', 'success')
    return redirect(url_for('detail_processus', id=processus_id))

# Routes pour les contrôles
@app.route('/processus/<int:processus_id>/controle/ajouter', methods=['POST'])
@login_required
def ajouter_controle(processus_id):
    """Ajouter un contrôle"""
    processus = Processus.query.get_or_404(processus_id)
    
    controle = ControleProcessus(
        processus_id=processus_id,
        nom=request.form['nom'],
        description=request.form.get('description'),
        type_controle=request.form['type_controle'],
        frequence=request.form.get('frequence'),
        responsable_id=request.form.get('responsable_id') or None,
        statut=request.form.get('statut', 'actif')
    )
    
    db.session.add(controle)
    db.session.commit()
    flash('Contrôle ajouté avec succès', 'success')
    return redirect(url_for('detail_processus', id=processus_id))

@app.route('/controle/<int:id>/modifier', methods=['POST'])
@login_required
def modifier_controle(id):
    controle = ControleProcessus.query.get_or_404(id)
    
    controle.nom = request.form['nom']
    controle.description = request.form.get('description')
    controle.type_controle = request.form['type_controle']
    controle.frequence = request.form.get('frequence')
    controle.etape_id = request.form.get('etape_id') or None
    controle.responsable_id = request.form.get('responsable_id') or None
    controle.statut = request.form.get('statut', 'actif')
    
    db.session.commit()
    
    # Synchronisation automatique
    synchroniser_processus_apres_modification(controle.processus_id, 'modification_controle', current_user.id)
    
    flash('Contrôle modifié avec succès', 'success')
    return redirect(url_for('detail_processus', id=controle.processus_id))

@app.route('/controle/<int:id>/supprimer', methods=['POST'])
@login_required
def supprimer_controle(id):
    controle = ControleProcessus.query.get_or_404(id)
    processus_id = controle.processus_id
    
    db.session.delete(controle)
    db.session.commit()
    
    # Synchronisation automatique
    synchroniser_processus_apres_modification(processus_id, 'suppression_controle', current_user.id)
    
    flash('Contrôle supprimé avec succès', 'success')
    return redirect(url_for('detail_processus', id=processus_id))

# Fonction de synchronisation automatique
def synchroniser_processus_apres_modification(processus_id, action_type, user_id):
    """Synchronise automatiquement les données après modification d'un processus"""
    from utils import synchroniser_donnees_globales
    
    processus = Processus.query.get(processus_id)
    if processus:
        processus.updated_at = datetime.utcnow()
        db.session.commit()
        
        print(f"🔄 Processus {processus.nom} synchronisé après {action_type}")
        
        # Synchronisation globale
        synchroniser_donnees_globales()

# API pour les données des processus
@app.route('/api/processus/<int:processus_id>/etapes-options')
@login_required
def api_etapes_options(processus_id):
    etapes = EtapeProcessus.query.filter_by(processus_id=processus_id).order_by(EtapeProcessus.ordre).all()
    return jsonify([{'id': e.id, 'nom': f"Étape {e.ordre}: {e.nom}"} for e in etapes])

@app.route('/api/processus/<int:processus_id>/statistiques')
@login_required
def api_statistiques_processus(processus_id):
    processus = Processus.query.get_or_404(processus_id)
    
    stats = {
        'total_etapes': len(processus.etapes),
        'total_sous_etapes': sum(len(etape.sous_etapes) for etape in processus.etapes),
        'total_zones_risque': len(processus.zones_risque),
        'total_controles': len(processus.controles),
        'zones_risque_par_niveau': {},
        'controles_par_type': {}
    }
    
    # Statistiques des zones de risque par niveau
    for zone in processus.zones_risque:
        niveau = zone.niveau_risque
        if niveau not in stats['zones_risque_par_niveau']:
            stats['zones_risque_par_niveau'][niveau] = 0
        stats['zones_risque_par_niveau'][niveau] += 1
    
    # Statistiques des contrôles par type
    for controle in processus.controles:
        type_controle = controle.type_controle
        if type_controle not in stats['controles_par_type']:
            stats['controles_par_type'][type_controle] = 0
        stats['controles_par_type'][type_controle] += 1
    
    return jsonify(stats)



@app.route('/cartographie/<int:id>/synchroniser', methods=['POST'])
@login_required
def synchroniser_cartographie(id):
    """Synchroniser manuellement une cartographie"""
    from utils import synchroniser_cartographie_complete
    
    success = synchroniser_cartographie_complete(id)
    
    if success:
        flash('Cartographie synchronisée avec succès', 'success')
    else:
        flash('Erreur lors de la synchronisation', 'error')
    
    return redirect(url_for('detail_cartographie', id=id))

def synchroniser_apres_action(cartographie_id, action_type):
    """Synchronise après chaque action importante"""
    from utils import synchroniser_cartographie_complete
    
    try:
        success = synchroniser_cartographie_complete(cartographie_id)
        if success:
            print(f"✅ Synchronisation après {action_type} réussie")
        else:
            print(f"⚠️ Synchronisation après {action_type} échouée")
    except Exception as e:
        print(f"❌ Erreur synchronisation après {action_type}: {e}")

@app.route('/cartographie/<int:id>/modifier', methods=['GET', 'POST'])
@login_required
def modifier_cartographie(id):
    """Modifier une cartographie avec synchronisation automatique"""
    from utils import synchroniser_cartographie_complete
    
    cartographie = Cartographie.query.get_or_404(id)
    form = CartographieForm(obj=cartographie)
    
    # Préparer les choix
    directions = [(d.id, d.nom) for d in Direction.query.all()]
    form.direction_id.choices = [(0, 'Sélectionnez une direction')] + directions
    form.service_id.choices = [(0, 'Sélectionnez un service')]
    
    if form.validate_on_submit():
        type_cartographie = request.form.get('type_cartographie', 'direction')
        
        # Gérer les valeurs
        direction_id = form.direction_id.data if form.direction_id.data and form.direction_id.data != 0 else None
        service_id = form.service_id.data if type_cartographie == 'service' and form.service_id.data and form.service_id.data != 0 else None
        
        # Validation
        if not direction_id:
            flash('Veuillez sélectionner une direction', 'error')
            return render_template('cartographie/form.html', form=form, action='modifier')
        
        # Mettre à jour la cartographie
        cartographie.nom = form.nom.data
        cartographie.description = form.description.data
        cartographie.direction_id = direction_id
        cartographie.service_id = service_id
        cartographie.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # 🔥 SYNCHRONISATION AUTOMATIQUE
        synchroniser_cartographie_complete(id)
        
        flash('Cartographie modifiée et synchronisée avec succès', 'success')
        return redirect(url_for('liste_cartographies'))
    
    # Pré-remplir les valeurs existantes
    if cartographie.direction_id:
        form.direction_id.data = cartographie.direction_id
    if cartographie.service_id:
        form.service_id.data = cartographie.service_id
        form.type_cartographie.data = 'service'
    else:
        form.type_cartographie.data = 'direction'
    
    return render_template('cartographie/form.html', 
                         form=form, 
                         cartographie=cartographie,
                         action='modifier')

@app.route('/cartographie/<int:id>/supprimer', methods=['POST'])
@login_required
def supprimer_cartographie(id):
    """Supprimer une cartographie avec synchronisation"""
    from models import db, Risque, EvaluationRisque, KRI, MesureKRI
    
    cartographie = Cartographie.query.get_or_404(id)
    
    # Vérifier les permissions
    if current_user.role != 'admin' and current_user.id != cartographie.created_by:
        flash('Vous n\'êtes pas autorisé à supprimer cette cartographie', 'error')
        return redirect(url_for('liste_cartographies'))
    
    try:
        # Récupérer tous les risques de cette cartographie
        risques = Risque.query.filter_by(cartographie_id=id).all()
        
        for risque in risques:
            # Supprimer les évaluations
            EvaluationRisque.query.filter_by(risque_id=risque.id).delete()
            
            # Supprimer les KRI et mesures
            kri = KRI.query.filter_by(risque_id=risque.id).first()
            if kri:
                MesureKRI.query.filter_by(kri_id=kri.id).delete()
                db.session.delete(kri)
            
            # Supprimer le risque
            db.session.delete(risque)
        
        # Supprimer la cartographie
        db.session.delete(cartographie)
        db.session.commit()
        
        # 🔥 SYNCHRONISATION GLOBALE
        from utils import synchroniser_donnees_globales
        synchroniser_donnees_globales()
        
        flash('Cartographie supprimée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('liste_cartographies'))

@app.route('/admin/synchroniser-toutes-cartographies', methods=['POST'])
@login_required
def synchroniser_toutes_cartographies():
    """Synchroniser toutes les cartographies (admin seulement)"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('dashboard'))
    
    from utils import synchroniser_toutes_cartographies as sync_all
    
    results = sync_all()
    success_count = sum(1 for r in results if r['success'])
    
    flash(f'{success_count}/{len(results)} cartographies synchronisées', 'success')
    return redirect(url_for('liste_cartographies'))

@app.route('/cartographie/<int:id>/verifier-incoherences')
@login_required
def verifier_incoherences_cartographie(id):
    """Vérifier les incohérences d'une cartographie"""
    from utils import verifier_incoherences_cartographie as check_incoherences
    
    result = check_incoherences(id)
    
    return render_template('cartographie/verifier_incoherences.html',
                         result=result,
                         cartographie_id=id)
# ============================================================================
# ROUTES CONFIGURATION AUDIT (VERSION SIMPLIFIÉE)
# ============================================================================

@app.route('/audit/configurations')
@login_required
def configurations_audit():
    """Page de configuration des audits - Version simplifiée"""
    if current_user.role not in ['admin', 'referent']:
        flash('Accès non autorisé', 'error')
        return redirect(url_for('liste_audits'))
    
    try:
        configurations = ConfigurationAudit.query.all()
        templates_constatations = TemplateConstatation.query.filter_by(est_actif=True).all()
        templates_recommandations = TemplateRecommandation.query.filter_by(est_actif=True).all()
    except Exception as e:
        print(f"⚠️ Erreur chargement configurations: {e}")
        # Retourner des listes vides si les tables n'existent pas encore
        configurations = []
        templates_constatations = []
        templates_recommandations = []
    
    return render_template('audit/configurations.html',
                         configurations=configurations,
                         templates_constatations=templates_constatations,
                         templates_recommandations=templates_recommandations)

@app.route('/audit/configuration/nouvelle', methods=['GET', 'POST'])
@login_required
def nouvelle_configuration_audit():
    """Créer une nouvelle configuration d'audit - Version simplifiée"""
    if current_user.role not in ['admin', 'referent']:
        flash('Accès non autorisé', 'error')
        return redirect(url_for('configurations_audit'))
    
    form = ConfigurationAuditForm()
    
    if form.validate_on_submit():
        try:
            configuration = ConfigurationAudit(
                nom_config=form.nom_config.data,
                type_audit=form.type_audit.data,
                duree_standard=form.duree_standard.data,
                seuil_gravite_min=form.seuil_gravite_min.data,
                seuil_gravite_max=form.seuil_gravite_max.data,
                categories_audit=['conformite', 'efficacite', 'efficience', 'securite']
            )
            
            db.session.add(configuration)
            db.session.commit()
            
            flash('Configuration d\'audit créée avec succès', 'success')
            return redirect(url_for('configurations_audit'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    return render_template('audit/form_configuration.html', form=form)

@app.route('/audit/template/constatation/nouveau', methods=['GET', 'POST'])
@login_required
def nouveau_template_constatation():
    """Créer un nouveau template de constatation - Version simplifiée"""
    if current_user.role not in ['admin', 'referent']:
        flash('Accès non autorisé', 'error')
        return redirect(url_for('configurations_audit'))
    
    form = TemplateConstatationForm()
    
    if form.validate_on_submit():
        try:
            template = TemplateConstatation(
                reference=form.reference.data,
                titre=form.titre.data,
                description=form.description.data,
                type_constatation=form.type_constatation.data,
                gravite_defaut=form.gravite_defaut.data,
                processus_concerne=form.processus_concerne.data,
                cause_racine_typique=form.cause_racine_typique.data,
                recommandation_standard=form.recommandation_standard.data
            )
            
            db.session.add(template)
            db.session.commit()
            
            flash('Template de constatation créé avec succès', 'success')
            return redirect(url_for('configurations_audit'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    return render_template('audit/form_template_constatation.html', form=form)

# ============================================================================
# ROUTES POUR INITIALISATION DES CONFIGURATIONS PAR DÉFAUT
# ============================================================================

@app.route('/audit/init-configurations')
@login_required
def init_configurations_audit():
    """Initialiser les configurations d'audit par défaut (admin seulement)"""
    if current_user.role != 'admin':
        flash('Accès non autorisé', 'error')
        return redirect(url_for('configurations_audit'))
    
    try:
        # Configurations par défaut
        configurations_defaut = [
            {
                'nom_config': 'Audit Interne Standard',
                'type_audit': 'interne',
                'duree_standard': 30,
                'seuil_gravite_min': 3,
                'seuil_gravite_max': 5
            },
            {
                'nom_config': 'Audit Conformité',
                'type_audit': 'conformite', 
                'duree_standard': 45,
                'seuil_gravite_min': 2,
                'seuil_gravite_max': 5
            },
            {
                'nom_config': 'Audit Sécurité',
                'type_audit': 'securite',
                'duree_standard': 60,
                'seuil_gravite_min': 3,
                'seuil_gravite_max': 5
            }
        ]
        
        for config_data in configurations_defaut:
            if not ConfigurationAudit.query.filter_by(nom_config=config_data['nom_config']).first():
                config = ConfigurationAudit(**config_data)
                db.session.add(config)
        
        # Templates de constatations par défaut
        templates_constatations_defaut = [
            {
                'reference': 'TEMP-CON-001',
                'titre': 'Documentation manquante',
                'description': 'La documentation requise pour le processus n\'est pas disponible ou incomplète.',
                'type_constatation': 'non_conformite',
                'gravite_defaut': 'moyenne',
                'processus_concerne': 'Tous processus',
                'cause_racine_typique': 'Absence de procédure documentée ou non application des procédures existantes.',
                'recommandation_standard': 'Élaborer et mettre en œuvre les procédures documentées manquantes.'
            },
            {
                'reference': 'TEMP-CON-002', 
                'titre': 'Non-respect des délais',
                'description': 'Les délais définis dans les procédures ne sont pas respectés.',
                'type_constatation': 'non_conformite',
                'gravite_defaut': 'mineure',
                'processus_concerne': 'Processus opérationnels',
                'cause_racine_typique': 'Charge de travail excessive ou mauvaise estimation des délais.',
                'recommandation_standard': 'Réviser les délais et mettre en place un suivi des échéances.'
            }
        ]
        
        for template_data in templates_constatations_defaut:
            if not TemplateConstatation.query.filter_by(reference=template_data['reference']).first():
                template = TemplateConstatation(**template_data)
                db.session.add(template)
        
        db.session.commit()
        flash('Configurations et templates d\'audit initialisés avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'initialisation: {str(e)}', 'error')
    
    return redirect(url_for('configurations_audit'))


@app.route('/audits')
@login_required
def liste_audits():
    """Liste de tous les audits avec filtres d'archivage"""
    show_archived = request.args.get('show_archived', 'false').lower() == 'true'
    
    if show_archived:
        audits = Audit.query.filter_by(is_archived=True).all()
    else:
        audits = Audit.query.filter_by(is_archived=False).all()
    
    # Calcul des statistiques
    stats = {
        'total': len(audits),
        'planifies': len([a for a in audits if a.statut == 'planifie']),
        'en_preparation': len([a for a in audits if a.sous_statut == 'preparation']),
        'en_collecte': len([a for a in audits if a.sous_statut == 'collecte']),
        'en_analyse': len([a for a in audits if a.sous_statut == 'analyse']),
        'en_redaction': len([a for a in audits if a.sous_statut == 'redaction']),
        'en_validation': len([a for a in audits if a.sous_statut == 'validation']),
        'clos': len([a for a in audits if a.statut == 'clos']),
        'constatations_total': sum(len(a.constatations) for a in audits),
        'recommandations_total': sum(len(a.recommandations) for a in audits),
        'plans_action_total': sum(len(a.plans_action) for a in audits),
        'archives': Audit.query.filter_by(is_archived=True).count()
    }
    
    return render_template('audits.html', 
                         audits=audits, 
                         stats=stats,
                         show_archived=show_archived)

@app.route('/audit/nouveau', methods=['GET', 'POST'])
@login_required
def nouvel_audit():
    """Créer un nouvel audit avec équipe complète"""
    # CORRECTION : Utiliser le bon formulaire
    form = AuditForm()  # Au lieu de SimpleAuditForm
    
    # Initialiser les choix DYNAMIQUEMENT
    form.type_audit.choices = [
        ('', 'Sélectionnez un type'),
        ('interne', 'Audit Interne'),
        ('externe', 'Audit Externe'),
        ('qualite', 'Audit Qualité'),
        ('conformite', 'Audit Conformité'),
        ('securite', 'Audit Sécurité'),
        ('performance', 'Audit Performance'),
        ('financier', 'Audit Financier'),
        ('operationnel', 'Audit Opérationnel'),
        ('systeme', 'Audit Système')
    ]
    
    # Récupérer les données pour les choix
    all_processus = Processus.query.all()
    all_users = User.query.all()
    
    # Processus
    if hasattr(form, 'processus_id'):
        form.processus_id.choices = [('', 'Sélectionnez un processus')] + [(p.id, p.nom) for p in all_processus]
    
    # Responsable
    if hasattr(form, 'responsable_id'):
        form.responsable_id.choices = [('', 'Sélectionnez un responsable')] + [(u.id, u.username) for u in all_users]
    
    # Équipes - VÉRIFIER SI LES CHAMPS EXISTENT DANS LE FORMULAIRE
    if hasattr(form, 'equipe_audit_ids'):
        form.equipe_audit_ids.choices = [(u.id, u.username) for u in all_users]
    
    if hasattr(form, 'participants_ids'):
        form.participants_ids.choices = [(u.id, u.username) for u in all_users]
    
    if hasattr(form, 'observateurs_ids'):
        form.observateurs_ids.choices = [(u.id, u.username) for u in all_users]
    
    if form.validate_on_submit():
        try:
            # Générer référence automatique
            dernier_audit = Audit.query.order_by(Audit.id.desc()).first()
            nouvelle_ref = f"AUD-{(dernier_audit.id + 1) if dernier_audit else 1:04d}"
            
            # Créer l'audit
            audit = Audit(
                reference=nouvelle_ref,
                titre=form.titre.data,
                description=form.description.data,
                type_audit=form.type_audit.data,
                date_debut_prevue=form.date_debut_prevue.data,
                date_fin_prevue=form.date_fin_prevue.data,
                portee=getattr(form, 'portee', '').data if hasattr(form, 'portee') else '',
                objectifs=getattr(form, 'objectifs', '').data if hasattr(form, 'objectifs') else '',
                criteres=getattr(form, 'criteres', '').data if hasattr(form, 'criteres') else '',
                parties_prenantes=getattr(form, 'parties_prenantes', '').data if hasattr(form, 'parties_prenantes') else '',
                created_by=current_user.id
            )
            
            # Gestion des IDs
            if hasattr(form, 'processus_id') and form.processus_id.data:
                audit.processus_id = int(form.processus_id.data)
            
            if hasattr(form, 'responsable_id') and form.responsable_id.data:
                audit.responsable_id = int(form.responsable_id.data)
            
            # Gestion des listes d'équipe - AVEC VÉRIFICATION
            if hasattr(form, 'equipe_audit_ids') and form.equipe_audit_ids.data:
                audit.equipe_audit_ids = ','.join(str(id) for id in form.equipe_audit_ids.data)
            
            if hasattr(form, 'participants_ids') and form.participants_ids.data:
                audit.participants_ids = ','.join(str(id) for id in form.participants_ids.data)
            
            if hasattr(form, 'observateurs_ids') and form.observateurs_ids.data:
                audit.observateurs_ids = ','.join(str(id) for id in form.observateurs_ids.data)
            
            # Statuts
            if hasattr(form, 'statut') and form.statut.data:
                audit.statut = form.statut.data
            else:
                audit.statut = 'planifie'
                
            if hasattr(form, 'sous_statut') and form.sous_statut.data:
                audit.sous_statut = form.sous_statut.data
            
            db.session.add(audit)
            db.session.commit()
            
            # Journaliser
            journaliser_action_audit(
                audit_id=audit.id,
                action_type='creation_audit',
                user_id=current_user.id,
                details={'reference': audit.reference, 'titre': audit.titre}
            )
            
            flash('Audit créé avec succès', 'success')
            return redirect(url_for('detail_audit', id=audit.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    return render_template('audit/form_audit.html', 
                         form=form, 
                         all_users=all_users)

@app.route('/audit/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_audit(id):
    """Modifier un audit existant"""
    audit = Audit.query.get_or_404(id)
    
    if not current_user.can_edit_audit(audit):
        flash('Vous n\'avez pas les permissions nécessaires', 'error')
        return redirect(url_for('detail_audit', id=id))
    
    # Utiliser AuditForm qui contient tous les champs nécessaires
    form = AuditForm(obj=audit)
    
    # Initialiser les choix DYNAMIQUEMENT
    form.type_audit.choices = [
        ('', 'Sélectionnez un type'),
        ('interne', 'Audit Interne'),
        ('externe', 'Audit Externe'),
        ('qualite', 'Audit Qualité'),
        ('conformite', 'Audit Conformité'),
        ('securite', 'Audit Sécurité'),
        ('performance', 'Audit Performance'),
        ('financier', 'Audit Financier'),
        ('operationnel', 'Audit Opérationnel'),
        ('systeme', 'Audit Système'),
        ('reglementaire', 'Audit Réglementaire'),
        ('fournisseur', 'Audit Fournisseur'),
        ('client', 'Audit Client'),
        ('certification', 'Audit de Certification'),
        ('environnement', 'Audit Environnemental'),
        ('social', 'Audit Social'),
        ('integrite', 'Audit d\'Intégrité')
    ]
    
    # Récupérer les données pour les choix
    all_processus = Processus.query.all()
    all_users = User.query.all()
    
    # Processus
    form.processus_id.choices = [('', 'Sélectionnez un processus')] + [(p.id, p.nom) for p in all_processus]
    
    # Responsable
    form.responsable_id.choices = [('', 'Sélectionnez un responsable')] + [(u.id, u.username) for u in all_users]
    
    # Équipes
    if hasattr(form, 'equipe_audit_ids'):
        form.equipe_audit_ids.choices = [(u.id, u.username) for u in all_users]
    
    if hasattr(form, 'participants_ids'):
        form.participants_ids.choices = [(u.id, u.username) for u in all_users]
    
    if hasattr(form, 'observateurs_ids'):
        form.observateurs_ids.choices = [(u.id, u.username) for u in all_users]
    
    # Pré-remplir les listes d'équipe
    if audit.equipe_audit_ids:
        if hasattr(form, 'equipe_audit_ids'):
            try:
                equipe_ids = [int(id.strip()) for id in audit.equipe_audit_ids.split(',') if id.strip()]
                form.equipe_audit_ids.data = equipe_ids
            except (ValueError, AttributeError):
                form.equipe_audit_ids.data = []
    
    if audit.participants_ids:
        if hasattr(form, 'participants_ids'):
            try:
                participants_ids = [int(id.strip()) for id in audit.participants_ids.split(',') if id.strip()]
                form.participants_ids.data = participants_ids
            except (ValueError, AttributeError):
                form.participants_ids.data = []
    
    if audit.observateurs_ids:
        if hasattr(form, 'observateurs_ids'):
            try:
                observateurs_ids = [int(id.strip()) for id in audit.observateurs_ids.split(',') if id.strip()]
                form.observateurs_ids.data = observateurs_ids
            except (ValueError, AttributeError):
                form.observateurs_ids.data = []
    
    if form.validate_on_submit():
        try:
            # Enregistrer l'ancien état pour le journal
            ancien_etat = {
                'titre': audit.titre,
                'type_audit': audit.type_audit,
                'statut': audit.statut,
                'sous_statut': audit.sous_statut,
                'responsable_id': audit.responsable_id
            }
            
            # Mettre à jour l'audit avec TOUS les champs
            audit.titre = form.titre.data
            audit.description = form.description.data
            audit.type_audit = form.type_audit.data
            audit.statut = form.statut.data
            audit.sous_statut = form.sous_statut.data if form.sous_statut.data else None
            
            # Gestion des IDs (convertir en string)
            if form.processus_id.data and form.processus_id.data != '':
                audit.processus_id = int(form.processus_id.data)
            else:
                audit.processus_id = None
                
            if form.responsable_id.data and form.responsable_id.data != '':
                audit.responsable_id = int(form.responsable_id.data)
            else:
                audit.responsable_id = None
            
            # Dates
            audit.date_debut_prevue = form.date_debut_prevue.data
            audit.date_fin_prevue = form.date_fin_prevue.data
            audit.date_debut_reelle = form.date_debut_reelle.data if hasattr(form, 'date_debut_reelle') else None
            audit.date_fin_reelle = form.date_fin_reelle.data if hasattr(form, 'date_fin_reelle') else None
            
            # Champs textuels
            audit.portee = form.portee.data
            audit.objectifs = form.objectifs.data
            audit.criteres = form.criteres.data
            audit.commentaires = form.commentaires.data if hasattr(form, 'commentaires') else None
            
            # Gestion des listes d'équipe
            if hasattr(form, 'equipe_audit_ids') and form.equipe_audit_ids.data:
                audit.equipe_audit_ids = ','.join(str(id) for id in form.equipe_audit_ids.data)
            else:
                audit.equipe_audit_ids = None
                
            if hasattr(form, 'participants_ids') and form.participants_ids.data:
                audit.participants_ids = ','.join(str(id) for id in form.participants_ids.data)
            else:
                audit.participants_ids = None
                
            if hasattr(form, 'observateurs_ids') and form.observateurs_ids.data:
                audit.observateurs_ids = ','.join(str(id) for id in form.observateurs_ids.data)
            else:
                audit.observateurs_ids = None
                
            if hasattr(form, 'parties_prenantes'):
                audit.parties_prenantes = form.parties_prenantes.data
            
            # Mettre à jour la date de modification
            audit.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Journaliser
            journaliser_action_audit(
                audit_id=audit.id,
                action_type='modification_audit',
                user_id=current_user.id,
                details={
                    'ancien_etat': ancien_etat, 
                    'nouvel_etat': {
                        'titre': audit.titre,
                        'type': audit.type_audit,
                        'statut': audit.statut,
                        'sous_statut': audit.sous_statut
                    }
                }
            )
            
            flash('Audit modifié avec succès', 'success')
            return redirect(url_for('detail_audit', id=audit.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la modification: {str(e)}', 'error')
    else:
        # Afficher les erreurs dans les flash messages
        if form.errors:
            for field, errors in form.errors.items():
                for error in errors:
                    flash(f'Erreur {field}: {error}', 'error')
    
    return render_template('audit/edit_audit.html', 
                         form=form, 
                         audit=audit, 
                         all_users=all_users)


@app.route('/audit/<int:id>/archive', methods=['POST'])
@csrf.exempt
@login_required
def archive_audit(id):
    """Archiver un audit"""
    audit = Audit.query.get_or_404(id)
    
    if not current_user.can_archive_audit(audit):
        flash('Vous n\'avez pas les permissions nécessaires', 'error')
        return redirect(url_for('detail_audit', id=id))
    
    try:
        audit.is_archived = True
        audit.archived_at = datetime.utcnow()
        audit.archived_by = current_user.id
        audit.statut = 'archive'
        
        # Archiver également toutes les constatations non closes
        for constatation in audit.constatations:
            if constatation.statut != 'clos':
                constatation.statut = 'archive'
                constatation.is_archived = True
        
        db.session.commit()
        
        # Journaliser
        journaliser_action_audit(
            audit_id=audit.id,
            action_type='archivage_audit',
            user_id=current_user.id,
            details={'motif': request.form.get('motif', '')}
        )
        
        flash('Audit archivé avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'archivage: {str(e)}', 'error')
    
    return redirect(url_for('liste_audits'))

@app.route('/audit/<int:id>/restaurer', methods=['POST'])
@csrf.exempt
@login_required
def restaurer_audit(id):
    """Restaurer un audit archivé"""
    audit = Audit.query.get_or_404(id)
    
    if not current_user.can_restore_audit(audit):
        flash('Vous n\'avez pas les permissions nécessaires', 'error')
        return redirect(url_for('liste_audits', show_archived=True))
    
    try:
        audit.is_archived = False
        audit.archived_at = None
        audit.archived_by = None
        audit.statut = 'planifie'  # Par défaut, replanifié
        
        # Restaurer les constatations
        for constatation in audit.constatations:
            if constatation.statut == 'archive':
                constatation.statut = 'a_analyser'
                constatation.is_archived = False
        
        db.session.commit()
        
        journaliser_action_audit(
            audit_id=audit.id,
            action_type='restauration_audit',
            user_id=current_user.id,
            details={}
        )
        
        flash('Audit restauré avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la restauration: {str(e)}', 'error')
    
    return redirect(url_for('liste_audits', show_archived=True))

@app.route('/audit/<int:id>/supprimer', methods=['POST'])
@login_required
def supprimer_audit(id):
    """Supprimer définitivement un audit"""
    audit = Audit.query.get_or_404(id)
    
    if not current_user.can_delete_audit(audit):
        flash('Vous n\'avez pas les permissions nécessaires', 'error')
        return redirect(url_for('liste_audits', show_archived=True))
    
    try:
        # Journaliser avant suppression
        journaliser_action_audit(
            audit_id=audit.id,
            action_type='suppression_audit',
            user_id=current_user.id,
            details={'reference': audit.reference, 'titre': audit.titre}
        )
        
        # Supprimer l'audit
        db.session.delete(audit)
        db.session.commit()
        
        flash('Audit supprimé définitivement', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('liste_audits', show_archived=True))

@app.route('/audit/<int:audit_id>/changer-statut', methods=['POST'])
@csrf.exempt
@login_required
def changer_statut_audit(audit_id):
    """Changer le statut d'un audit (automatique ou manuel)"""
    audit = Audit.query.get_or_404(audit_id)
    
    if not current_user.can_edit_audit(audit):
        return jsonify({'success': False, 'message': 'Permission refusée'}), 403
    
    nouveau_statut = request.form.get('statut')
    sous_statut = request.form.get('sous_statut')
    
    ancien_statut = audit.statut
    ancien_sous_statut = audit.sous_statut
    
    try:
        if nouveau_statut:
            audit.statut = nouveau_statut
        
        if sous_statut:
            audit.sous_statut = sous_statut
        
        audit.updated_at = datetime.utcnow()
        db.session.commit()
        
        # Journaliser le changement
        journaliser_action_audit(
            audit_id=audit.id,
            action_type='changement_statut',
            user_id=current_user.id,
            details={
                'ancien_statut': ancien_statut,
                'nouveau_statut': nouveau_statut,
                'ancien_sous_statut': ancien_sous_statut,
                'nouveau_sous_statut': sous_statut
            }
        )
        
        return jsonify({
            'success': True,
            'message': 'Statut mis à jour',
            'statut': audit.statut,
            'sous_statut': audit.sous_statut
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/audit/<int:audit_id>/dashboard')
@login_required
def dashboard_audit(audit_id):
    """Dashboard avancé d'un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    # Calcul des statistiques détaillées
    stats = {
        'progression_globale': audit.progression_globale,
        'taux_realisation_recommandations': audit.taux_realisation_recommandations,
        'taux_realisation_plans': audit.taux_realisation_plans,
        'score_global': audit.score_global,
        'couleur_progression': audit.couleur_progression,  # ← CORRECTION: pas de parenthèses!
        'constatations_par_type': {},
        'recommandations_par_statut': {},
        'plans_action_par_statut': {},
        'risques_associes': 0  # Initialisation
    }
    
    # Constatations par type
    for constatation in audit.constatations:
        if constatation.type_constatation not in stats['constatations_par_type']:
            stats['constatations_par_type'][constatation.type_constatation] = 0
        stats['constatations_par_type'][constatation.type_constatation] += 1
    
    # Recommandations par statut
    for recommandation in audit.recommandations:
        if recommandation.statut not in stats['recommandations_par_statut']:
            stats['recommandations_par_statut'][recommandation.statut] = 0
        stats['recommandations_par_statut'][recommandation.statut] += 1
    
    # Plans d'action par statut
    for plan in audit.plans_action:
        if plan.statut not in stats['plans_action_par_statut']:
            stats['plans_action_par_statut'][plan.statut] = 0
        stats['plans_action_par_statut'][plan.statut] += 1
    
    # RÉCUPÉRER LES RISQUES ASSOCIÉS
    risques_associes = []
    risques_ids_vus = set()
    
    # Risques via les recommandations
    for recommandation in audit.recommandations:
        if recommandation.risque_id and recommandation.risque_id not in risques_ids_vus:
            risque = Risque.query.get(recommandation.risque_id)
            if risque:
                risques_associes.append({
                    'risque': risque,
                    'types_association': ['recommandation']
                })
                risques_ids_vus.add(recommandation.risque_id)
    
    # Risques via les plans d'action
    for plan in audit.plans_action:
        if plan.risque_id and plan.risque_id not in risques_ids_vus:
            risque = Risque.query.get(plan.risque_id)
            if risque:
                # Vérifier si le risque est déjà dans la liste (par recommandation)
                risque_existant = next((r for r in risques_associes if r['risque'].id == plan.risque_id), None)
                if risque_existant:
                    risque_existant['types_association'].append('plan_action')
                else:
                    risques_associes.append({
                        'risque': risque,
                        'types_association': ['plan_action']
                    })
                risques_ids_vus.add(plan.risque_id)
    
    # Mettre à jour le nombre de risques associés dans les stats
    stats['risques_associes'] = len(risques_associes)
    
    return render_template('audit/dashboard.html', 
                         audit=audit, 
                         stats=stats,
                         risques_associes=risques_associes,
                         datetime=datetime)

@app.route('/audit/<int:audit_id>/matrice-maturite', methods=['GET', 'POST'])
@login_required
def matrice_maturite_audit(audit_id):
    """Afficher et gérer la matrice de maturité/conformité"""
    audit = Audit.query.get_or_404(audit_id)
    
    # Charger les matrices existantes
    matrices = MatriceMaturite.query.filter_by(audit_id=audit_id).all()
    
    # Gérer le formulaire si c'est une requête POST
    if request.method == 'POST':
        try:
            # Récupérer les données du formulaire
            exigence = request.form.get('exigence', '').strip()
            niveau_conformite = request.form.get('niveau_conformite', '')
            commentaire = request.form.get('commentaire', '').strip()
            risques_associes = request.form.get('risques_associes', '').strip()
            
            # Validation basique
            if not exigence or not niveau_conformite:
                flash('L\'exigence et le niveau de conformité sont requis', 'error')
                return redirect(url_for('matrice_maturite_audit', audit_id=audit_id))
            
            # Créer une nouvelle matrice SANS created_by
            matrice = MatriceMaturite(
                audit_id=audit_id,
                exigence=exigence,
                niveau_conformite=niveau_conformite,
                commentaire=commentaire if commentaire else None,
                risques_associes=risques_associes if risques_associes else None
            )
            
            db.session.add(matrice)
            db.session.commit()
            
            flash('Exigence ajoutée à la matrice avec succès', 'success')
            return redirect(url_for('matrice_maturite_audit', audit_id=audit_id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de l\'ajout: {str(e)}', 'error')
    
    return render_template('audit/matrice_maturite.html',
                         audit=audit,
                         matrices=matrices)


@app.route('/api/audit/<int:audit_id>/statistiques-temps-reel')
@login_required
def api_statistiques_temps_reel(audit_id):
    """API pour les statistiques en temps réel"""
    audit = Audit.query.get_or_404(audit_id)
    
    data = {
        'progression_globale': audit.progression_globale,
        'taux_realisation_recommandations': audit.taux_realisation_recommandations,
        'score_global': audit.score_global,
        'couleur_progression': audit.get_couleur_progression(),
        'constatations_total': len(audit.constatations),
        'constatations_closes': len([c for c in audit.constatations if c.statut == 'clos']),
        'recommandations_total': len(audit.recommandations),
        'recommandations_terminees': len([r for r in audit.recommandations if r.statut == 'termine']),
        'plans_action_total': len(audit.plans_action),
        'plans_action_termines': len([p for p in audit.plans_action if p.statut == 'termine']),
        'plans_en_retard': len([p for p in audit.plans_action if p.est_en_retard]),
        'derniere_maj': audit.updated_at.isoformat() if audit.updated_at else None
    }
    
    return jsonify(data)


@app.route('/audit/<int:audit_id>/export/rapport-complet', methods=['GET'])
@login_required
def export_rapport_audit_complet(audit_id):
    """Exporter le rapport d'audit complet en PDF"""
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from io import BytesIO
    
    audit = Audit.query.get_or_404(audit_id)
    
    # Créer le PDF en mémoire
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    # Style personnalisé
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=30
    )
    
    # Titre
    story.append(Paragraph(f"Rapport d'Audit - {audit.reference}", title_style))
    story.append(Paragraph(f"Titre: {audit.titre}", styles['Normal']))
    story.append(Spacer(1, 12))
    
    # Informations générales
    story.append(Paragraph("Informations Générales", styles['Heading2']))
    
    info_data = [
        ['Référence', audit.reference],
        ['Type', audit.type_audit],
        ['Statut', audit.statut],
        ['Responsable', audit.responsable.username if audit.responsable else 'Non défini'],
        ['Dates', f"{audit.date_debut_prevue.strftime('%d/%m/%Y') if audit.date_debut_prevue else 'N/A'} - {audit.date_fin_prevue.strftime('%d/%m/%Y') if audit.date_fin_prevue else 'N/A'}"],
        ['Score global', f"{audit.score_global}/100"],
    ]
    
    info_table = Table(info_data, colWidths=[2*inch, 4*inch])
    info_table.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (0,-1), colors.lightgrey),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 20))
    
    # Constatations
    story.append(Paragraph("Constatations", styles['Heading2']))
    if audit.constatations:
        constat_data = [['Réf.', 'Description', 'Type', 'Gravité', 'Statut']]
        for constat in audit.constatations:
            constat_data.append([
                constat.reference,
                constat.description[:100] + '...' if len(constat.description) > 100 else constat.description,
                constat.type_constatation,
                constat.gravite,
                constat.statut
            ])
        
        constat_table = Table(constat_data, colWidths=[0.5*inch, 2.5*inch, inch, inch, inch])
        constat_table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
        ]))
        story.append(constat_table)
    else:
        story.append(Paragraph("Aucune constatation", styles['Normal']))
    
    story.append(Spacer(1, 20))
    
    # Recommandations
    story.append(Paragraph("Recommandations", styles['Heading2']))
    if audit.recommandations:
        reco_data = [['Réf.', 'Description', 'Priorité', 'Statut', 'Avancement']]
        for reco in audit.recommandations:
            reco_data.append([
                reco.reference,
                reco.description[:80] + '...' if len(reco.description) > 80 else reco.description,
                reco.score_priorite,
                reco.statut,
                f"{reco.taux_avancement}%"
            ])
        
        reco_table = Table(reco_data, colWidths=[0.5*inch, 3*inch, 0.7*inch, inch, inch])
        reco_table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
        ]))
        story.append(reco_table)
    
    story.append(Spacer(1, 20))
    
    # Pied de page
    story.append(Paragraph(f"Généré le {datetime.utcnow().strftime('%d/%m/%Y à %H:%M')} par {current_user.username}", 
                          ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, alignment=1)))
    
    # Générer le PDF
    doc.build(story)
    
    buffer.seek(0)
    return send_file(buffer, 
                    as_attachment=True, 
                    download_name=f"rapport_audit_{audit.reference}.pdf",
                    mimetype='application/pdf')

@app.route('/audit/<int:audit_id>/export/synthese-word', methods=['GET'])
@login_required
def export_synthese_word(audit_id):
    """Exporter la synthèse en format Word"""
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from io import BytesIO
    
    audit = Audit.query.get_or_404(audit_id)
    
    # Créer le document Word
    doc = Document()
    
    # Titre
    title = doc.add_heading(f'Rapport d\'Audit - {audit.reference}', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Informations générales
    doc.add_heading('Informations Générales', level=1)
    
    info_table = doc.add_table(rows=6, cols=2)
    info_table.style = 'Light Shading Accent 1'
    
    data = [
        ('Référence', audit.reference),
        ('Titre', audit.titre),
        ('Type', audit.type_audit),
        ('Statut', audit.statut),
        ('Responsable', audit.responsable.username if audit.responsable else 'Non défini'),
        ('Dates', f"{audit.date_debut_prevue.strftime('%d/%m/%Y') if audit.date_debut_prevue else 'N/A'} - {audit.date_fin_prevue.strftime('%d/%m/%Y') if audit.date_fin_prevue else 'N/A'}"),
    ]
    
    for i, (label, value) in enumerate(data):
        row = info_table.rows[i]
        row.cells[0].text = label
        row.cells[1].text = str(value)
    
    # Statistiques
    doc.add_heading('Statistiques', level=1)
    
    stats_data = [
        ('Score global', f'{audit.score_global}/100'),
        ('Constatations', f'{len(audit.constatations)}'),
        ('Recommandations', f'{len(audit.recommandations)}'),
        ('Plans d\'action', f'{len(audit.plans_action)}'),
    ]
    
    stats_table = doc.add_table(rows=4, cols=2)
    stats_table.style = 'Light Grid Accent 1'
    
    for i, (label, value) in enumerate(stats_data):
        row = stats_table.rows[i]
        row.cells[0].text = label
        row.cells[1].text = value
    
    # Sauvegarder dans un buffer
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    
    return send_file(buffer, 
                    as_attachment=True, 
                    download_name=f"synthese_audit_{audit.reference}.docx",
                    mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document')

@app.route('/audit/<int:audit_id>/journal')
@login_required
def journal_audit(audit_id):
    """Afficher le journal d'audit complet"""
    audit = Audit.query.get_or_404(audit_id)
    
    # Récupérer les entrées du journal triées par date décroissante
    journal_entries = JournalAudit.query.filter_by(audit_id=audit_id)\
                                       .order_by(JournalAudit.created_at.desc())\
                                       .all()
    
    return render_template('audit/journal.html',
                         audit=audit,
                         journal_entries=journal_entries,
                         datetime=datetime,  # ← IMPORTANT : passer datetime au template
                         now=datetime.utcnow)  # ← passer la fonction maintenant

# ============================================================================
# ROUTES DE SUPPRESSION POUR AUDIT
# ============================================================================

@app.route('/audit/<int:audit_id>/constatation/<int:constatation_id>/supprimer', methods=['POST'])
@csrf.exempt
@login_required
def supprimer_constatation(audit_id, constatation_id):
    """Supprimer une constatation d'audit"""
    constatation = Constatation.query.get_or_404(constatation_id)
    
    # Vérifier que la constatation appartient bien à l'audit
    if constatation.audit_id != audit_id:
        flash('Cette constatation ne fait pas partie de cet audit', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    try:
        # Supprimer les recommandations associées
        Recommandation.query.filter_by(constatation_id=constatation_id).delete()
        
        # Supprimer la constatation
        db.session.delete(constatation)
        db.session.commit()
        
        flash('Constatation supprimée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/audit/<int:audit_id>/recommandation/<int:recommandation_id>/supprimer', methods=['POST'])
@csrf.exempt
@login_required
def supprimer_recommandation(audit_id, recommandation_id):
    """Supprimer une recommandation d'audit"""
    recommandation = Recommandation.query.get_or_404(recommandation_id)
    
    # Vérifier que la recommandation appartient bien à l'audit
    if recommandation.audit_id != audit_id:
        flash('Cette recommandation ne fait pas partie de cet audit', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    try:
        # Vérifier s'il y a des plans d'action associés
        if recommandation.plan_action:
            flash('Impossible de supprimer cette recommandation car elle a un plan d\'action associé', 'error')
            return redirect(url_for('detail_audit', id=audit_id))
        
        # Supprimer la recommandation
        db.session.delete(recommandation)
        db.session.commit()
        
        flash('Recommandation supprimée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))


@app.route('/audit/<int:audit_id>/journal/export')
@login_required
def export_journal_audit(audit_id):
    """Exporter le journal d'audit en format CSV ou PDF"""
    from flask import Response
    from io import StringIO
    import csv
    
    audit = Audit.query.get_or_404(audit_id)
    
    # Récupérer les entrées du journal
    journal_entries = JournalAudit.query.filter_by(audit_id=audit_id)\
                                       .order_by(JournalAudit.created_at.desc())\
                                       .all()
    
    format_type = request.args.get('format', 'csv')
    
    if format_type == 'csv':
        # Générer un CSV
        output = StringIO()
        writer = csv.writer(output, delimiter=';', quoting=csv.QUOTE_ALL)
        
        # En-tête
        writer.writerow(['Date', 'Utilisateur', 'Action', 'Détails', 'Signature'])
        
        # Données
        for entry in journal_entries:
            writer.writerow([
                entry.created_at.strftime('%d/%m/%Y %H:%M'),
                entry.utilisateur.username if entry.utilisateur else 'Système',
                entry.action,
                str(entry.details)[:500],  # Limiter la taille
                entry.signature or ''
            ])
        
        output.seek(0)
        
        response = Response(
            output.getvalue(),
            mimetype='text/csv; charset=utf-8',
            headers={
                'Content-Disposition': f'attachment; filename=journal_audit_{audit.reference}_{datetime.now().strftime("%Y%m%d")}.csv'
            }
        )
        return response
    
    elif format_type == 'pdf':
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.lib import colors
            from io import BytesIO
            
            buffer = BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=letter)
            story = []
            styles = getSampleStyleSheet()
            
            # Style personnalisé
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=16,
                spaceAfter=30
            )
            
            # Titre
            story.append(Paragraph(f"Journal d'Audit - {audit.reference}", title_style))
            story.append(Paragraph(f"Audit: {audit.titre}", styles['Normal']))
            story.append(Spacer(1, 12))
            
            # Table des données
            data = [['Date', 'Utilisateur', 'Action', 'Détails']]
            
            for entry in journal_entries:
                data.append([
                    entry.created_at.strftime('%d/%m/%Y %H:%M'),
                    entry.utilisateur.username if entry.utilisateur else 'Système',
                    entry.action,
                    str(entry.details)[:200] + '...' if len(str(entry.details)) > 200 else str(entry.details)
                ])
            
            table = Table(data, colWidths=[1.5*inch, 1*inch, 1.5*inch, 3*inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            
            story.append(table)
            story.append(Spacer(1, 20))
            story.append(Paragraph(f"Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}", 
                                  ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8)))
            
            doc.build(story)
            buffer.seek(0)
            
            response = Response(
                buffer.getvalue(),
                mimetype='application/pdf',
                headers={
                    'Content-Disposition': f'attachment; filename=journal_audit_{audit.reference}_{datetime.now().strftime("%Y%m%d")}.pdf'
                }
            )
            return response
            
        except ImportError:
            flash('Export PDF non disponible. Le module ReportLab n\'est pas installé.', 'error')
            return redirect(url_for('journal_audit', audit_id=audit_id))
    
    else:
        flash('Format d\'export non supporté', 'error')
        return redirect(url_for('journal_audit', audit_id=audit_id))

    

@app.route('/audit/<int:audit_id>/plan-action/<int:plan_id>/supprimer', methods=['POST'])
@csrf.exempt
@login_required
def supprimer_plan_action_audit(audit_id, plan_id):
    """Supprimer un plan d'action d'audit"""
    plan_action = PlanAction.query.get_or_404(plan_id)
    
    # Vérifier que le plan d'action appartient bien à l'audit
    if plan_action.audit_id != audit_id:
        flash('Ce plan d\'action ne fait pas partie de cet audit', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    try:
        # Supprimer les étapes du plan d'action
        EtapePlanAction.query.filter_by(plan_action_id=plan_id).delete()
        
        # Supprimer le plan d'action
        db.session.delete(plan_action)
        db.session.commit()
        
        flash('Plan d\'action supprimé avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))



@app.route('/audit/<int:audit_id>/dissocier-risque/<int:risque_id>', methods=['POST'])
@csrf.exempt
@login_required
def dissocier_risque_audit(audit_id, risque_id):
    """Dissocier un risque de l'audit"""
    try:
        # Dissocier le risque des recommandations
        recommandations = Recommandation.query.filter_by(
            audit_id=audit_id, 
            risque_id=risque_id
        ).all()
        
        for recommandation in recommandations:
            recommandation.risque_id = None
        
        # Dissocier le risque des plans d'action
        plans_action = PlanAction.query.filter_by(
            audit_id=audit_id, 
            risque_id=risque_id
        ).all()
        
        for plan in plans_action:
            plan.risque_id = None
        
        db.session.commit()
        flash('Risque dissocié de l\'audit avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la dissociation: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

# ============================================================================
# ROUTES POUR LA GESTION AVANCÉE DES RISQUES DANS LES AUDITS
# ============================================================================

@app.route('/api/risques/cartographie/<int:cartographie_id>')
@login_required
def api_risques_par_cartographie(cartographie_id):
    """API pour récupérer les risques d'une cartographie spécifique"""
    cartographie = Cartographie.query.get_or_404(cartographie_id)
    risques = Risque.query.filter_by(cartographie_id=cartographie_id, is_archived=False).all()
    
    risques_data = []
    for risque in risques:
        derniere_eval = EvaluationRisque.query.filter_by(risque_id=risque.id).order_by(EvaluationRisque.created_at.desc()).first()
        
        risque_info = {
            'id': risque.id,
            'reference': risque.reference,
            'intitule': risque.intitule,
            'categorie': risque.categorie,
            'cartographie_nom': cartographie.nom,
            'evaluation': {
                'niveau_risque': derniere_eval.niveau_risque if derniere_eval else 'Non évalué',
                'score': derniere_eval.score_risque if derniere_eval else 0,
                'impact': derniere_eval.impact if derniere_eval else None,
                'probabilite': derniere_eval.probabilite if derniere_eval else None
            } if derniere_eval else None
        }
        risques_data.append(risque_info)
    
    return jsonify(risques_data)

@app.route('/audit/<int:audit_id>/recommandation/<int:recommandation_id>/associer-risques', methods=['POST'])
@csrf.exempt
@login_required
def associer_risques_recommandation(audit_id, recommandation_id):
    """Associer plusieurs risques à une recommandation"""
    recommandation = Recommandation.query.get_or_404(recommandation_id)
    risque_ids = request.form.getlist('risque_ids')
    
    try:
        for risque_id in risque_ids:
            if risque_id:  # Vérifier que l'ID n'est pas vide
                # Vérifier si l'association existe déjà
                existing = Recommandation.query.filter_by(
                    id=recommandation_id, 
                    risque_id=risque_id
                ).first()
                
                if not existing:
                    # Créer une nouvelle recommandation pour chaque risque
                    nouvelle_recommandation = Recommandation(
                        description=recommandation.description,
                        type_recommandation=recommandation.type_recommandation,
                        delai_mise_en_oeuvre=recommandation.delai_mise_en_oeuvre,
                        date_echeance=recommandation.date_echeance,
                        audit_id=audit_id,
                        constatation_id=recommandation.constatation_id,
                        risque_id=int(risque_id),
                        responsable_id=recommandation.responsable_id,
                        statut=recommandation.statut,
                        created_by=current_user.id
                    )
                    db.session.add(nouvelle_recommandation)
        
        db.session.commit()
        flash(f'{len(risque_ids)} risque(s) associé(s) à la recommandation', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'association: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))




@app.route('/audit/<int:audit_id>/plan-action/<int:plan_id>/associer-risques', methods=['POST'])
@csrf.exempt
@login_required
def associer_risques_plan_action(audit_id, plan_id):
    """Associer plusieurs risques à un plan d'action"""
    plan_action = PlanAction.query.get_or_404(plan_id)
    risque_ids = request.form.getlist('risque_ids')
    
    try:
        for risque_id in risque_ids:
            if risque_id:  # Vérifier que l'ID n'est pas vide
                # Vérifier si l'association existe déjà
                existing = PlanAction.query.filter_by(
                    id=plan_id, 
                    risque_id=risque_id
                ).first()
                
                if not existing:
                    # Créer un nouveau plan d'action pour chaque risque
                    nouveau_plan = PlanAction(
                        nom=f"{plan_action.nom} - {risque_id}",
                        description=plan_action.description,
                        date_debut=plan_action.date_debut,
                        date_fin_prevue=plan_action.date_fin_prevue,
                        audit_id=audit_id,
                        recommandation_id=plan_action.recommandation_id,
                        risque_id=int(risque_id),
                        responsable_id=plan_action.responsable_id,
                        statut=plan_action.statut,
                        created_by=current_user.id
                    )
                    db.session.add(nouveau_plan)
        
        db.session.commit()
        flash(f'{len(risque_ids)} risque(s) associé(s) au plan d\'action', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'association: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/recommandation/<int:recommandation_id>/maj-statut', methods=['POST'])
@csrf.exempt
@login_required
def maj_statut_recommandation(recommandation_id):
    """Mettre à jour le statut d'une recommandation"""
    recommandation = Recommandation.query.get_or_404(recommandation_id)
    nouveau_statut = request.form.get('statut')
    taux_avancement = request.form.get('taux_avancement')
    
    if nouveau_statut in ['a_traiter', 'en_cours', 'termine', 'retarde']:
        recommandation.statut = nouveau_statut
        
        if taux_avancement:
            recommandation.taux_avancement = int(taux_avancement)
        
        recommandation.updated_at = datetime.utcnow()
        db.session.commit()
        flash('Statut de la recommandation mis à jour', 'success')
    else:
        flash('Statut invalide', 'error')
    
    return redirect(url_for('detail_audit', id=recommandation.audit_id))

@app.route('/audit/<int:id>')
@login_required
def detail_audit(id):
    """Détail complet d'un audit"""
    audit = Audit.query.get_or_404(id)
    
    # Récupérer toutes les données nécessaires
    users = User.query.all()
    processus_list = Processus.query.all()
    risques_list = Risque.query.filter_by(is_archived=False).all()
    cartographies_list = Cartographie.query.all()
    
    # Calculer le total des preuves
    total_preuves = 0
    for constatation in audit.constatations:
        if hasattr(constatation, 'get_preuves_list'):
            preuves_list = constatation.get_preuves_list
            total_preuves += len(preuves_list) if preuves_list else 0
    
    # Récupérer les recommandations et plans d'action
    recommandations = audit.recommandations
    plans_action = audit.plans_action
    
    # Calculer les risques associés
    risques_associes = []
    risques_ids_vus = set()
    
    # Risques via les recommandations
    for recommandation in recommandations:
        if recommandation.risque_id and recommandation.risque_id not in risques_ids_vus:
            risque = Risque.query.get(recommandation.risque_id)
            if risque:
                risques_associes.append(risque)
                risques_ids_vus.add(recommandation.risque_id)
    
    # Risques via les plans d'action
    for plan in plans_action:
        if plan.risque_id and plan.risque_id not in risques_ids_vus:
            risque = Risque.query.get(plan.risque_id)
            if risque:
                risques_associes.append(risque)
                risques_ids_vus.add(plan.risque_id)
    
    return render_template(
        'audit/detail_audit.html', 
        audit=audit, 
        recommandations=recommandations,
        plans_action=plans_action,
        users=users,
        processus_list=processus_list,
        risques_list=risques_list,
        cartographies_list=cartographies_list,
        risques_associes=risques_associes,
        total_preuves=total_preuves,
        datetime=datetime,
        now=datetime.utcnow
    )

# ============================================================================
# FONCTIONS UTILITAIRES POUR AUDIT
# ============================================================================

def historiser_action_audit(audit_id, action_type, user_id, donnees=None):
    """Historiser les actions sur les audits"""
    from models import HistoriqueModification
    
    try:
        historique = HistoriqueModification(
            entite_type='audit',
            entite_id=audit_id,
            utilisateur_id=user_id,
            modifications={
                'action': action_type,
                'donnees': donnees or {},
                'timestamp': datetime.utcnow().isoformat()
            },
            date_modification=datetime.utcnow()
        )
        
        db.session.add(historique)
        db.session.commit()
        print(f"📝 Action audit historisée: {action_type} pour audit {audit_id}")
        
    except Exception as e:
        print(f"❌ Erreur historisation action audit: {str(e)}")
        db.session.rollback()

def generer_rapport_audit_complet(audit_id):
    """Générer un rapport d'audit complet avec toutes les sécurités"""
    from datetime import datetime
    
    audit = Audit.query.get_or_404(audit_id)
    
    # Fonction pour récupérer un attribut en toute sécurité
    def safe_getattr(obj, attr, default=None):
        try:
            return getattr(obj, attr, default)
        except (AttributeError, TypeError):
            return default
    
    # Fonction pour formater une date
    def format_date(date_obj):
        if date_obj and hasattr(date_obj, 'isoformat'):
            return date_obj.isoformat()
        return None
    
    # Récupérer les données en toute sécurité
    date_debut_prevue = safe_getattr(audit, 'date_debut_prevue')
    date_fin_prevue = safe_getattr(audit, 'date_fin_prevue')
    date_debut_reelle = safe_getattr(audit, 'date_debut_reelle')
    date_fin_reelle = safe_getattr(audit, 'date_fin_reelle')
    
    # Récupérer couleur_progression (propriété ou méthode)
    try:
        couleur_progression = audit.couleur_progression
    except AttributeError:
        try:
            couleur_progression = audit.get_couleur_progression()
        except (AttributeError, TypeError):
            couleur_progression = 'secondary'
    
    rapport = {
        'audit': {
            'reference': audit.reference,
            'titre': audit.titre,
            'type': audit.type_audit,
            'statut': audit.statut,
            'sous_statut': audit.sous_statut,
            'dates': {
                'debut_prevue': format_date(date_debut_prevue),
                'fin_prevue': format_date(date_fin_prevue),
                'debut_reelle': format_date(date_debut_reelle),
                'fin_reelle': format_date(date_fin_reelle)
            },
            'score_global': safe_getattr(audit, 'score_global', 0),
            'couleur_progression': couleur_progression
        },
        'constatations': [],
        'recommandations': [],
        'plans_action': [],
        'statistiques': {
            'total_constatations': len(audit.constatations),
            'constatations_par_type': {},
            'recommandations_par_statut': {},
            'plans_action_actifs': len([p for p in audit.plans_action if p.statut != 'termine']),
            'progression_globale': safe_getattr(audit, 'progression_globale', 0),
            'taux_realisation_recommandations': safe_getattr(audit, 'taux_realisation_recommandations', 0)
        }
    }
    
    # Compiler les constatations
    for constat in audit.constatations:
        constat_data = {
            'reference': constat.reference,
            'description': constat.description,
            'type': constat.type_constatation,
            'gravite': safe_getattr(constat, 'gravite'),
            'criticite': safe_getattr(constat, 'criticite'),
            'processus_concerne': safe_getattr(constat, 'processus_concerne'),
            'statut': safe_getattr(constat, 'statut')
        }
        rapport['constatations'].append(constat_data)
        
        # Statistiques par type
        type_constatation = constat.type_constatation or 'non_defini'
        if type_constatation not in rapport['statistiques']['constatations_par_type']:
            rapport['statistiques']['constatations_par_type'][type_constatation] = 0
        rapport['statistiques']['constatations_par_type'][type_constatation] += 1
    
    # Compiler les recommandations
    for recommandation in audit.recommandations:
        reco_data = {
            'description': recommandation.description,
            'type': recommandation.type_recommandation,
            'categorie': safe_getattr(recommandation, 'categorie'),
            'statut': safe_getattr(recommandation, 'statut'),
            'score_priorite': safe_getattr(recommandation, 'score_priorite', 0),
            'taux_avancement': safe_getattr(recommandation, 'taux_avancement', 0)
        }
        
        # Date d'échéance
        date_echeance = safe_getattr(recommandation, 'date_echeance')
        if date_echeance and hasattr(date_echeance, 'strftime'):
            reco_data['date_echeance'] = date_echeance.strftime('%d/%m/%Y')
        else:
            reco_data['date_echeance'] = None
            
        rapport['recommandations'].append(reco_data)
        
        # Statistiques par statut
        statut = safe_getattr(recommandation, 'statut', 'non_defini')
        if statut not in rapport['statistiques']['recommandations_par_statut']:
            rapport['statistiques']['recommandations_par_statut'][statut] = 0
        rapport['statistiques']['recommandations_par_statut'][statut] += 1
    
    # Compiler les plans d'action
    for plan in audit.plans_action:
        plan_data = {
            'nom': plan.nom,
            'description': plan.description,
            'statut': safe_getattr(plan, 'statut'),
            'pourcentage_realisation': safe_getattr(plan, 'pourcentage_realisation', 0),
            'progression_reelle': safe_getattr(plan, 'progression_reelle', 0),
            'efficacite': safe_getattr(plan, 'efficacite'),
            'score_efficacite': safe_getattr(plan, 'score_efficacite', 0)
        }
        
        # Dates
        plan_data['dates'] = {}
        for date_field in ['date_debut', 'date_fin_prevue', 'date_fin_reelle']:
            date_value = safe_getattr(plan, date_field)
            if date_value and hasattr(date_value, 'strftime'):
                plan_data['dates'][date_field] = date_value.strftime('%d/%m/%Y')
            else:
                plan_data['dates'][date_field] = None
                
        rapport['plans_action'].append(plan_data)
    
    return rapport

@app.route('/sous-action/<int:sous_action_id>/modifier-statut', methods=['POST'])
@csrf.exempt
@login_required
def modifier_statut_sous_action(sous_action_id):
    """Modifier le statut d'une sous-action"""
    sous_action = SousAction.query.get_or_404(sous_action_id)
    nouveau_statut = request.form.get('statut')
    
    if nouveau_statut in ['a_faire', 'en_cours', 'termine']:
        ancien_statut = sous_action.statut
        sous_action.statut = nouveau_statut
        sous_action.updated_at = datetime.utcnow()
        
        # Si terminé, mettre à jour la date de fin et le pourcentage
        if nouveau_statut == 'termine':
            sous_action.pourcentage_realisation = 100
            sous_action.date_fin_reelle = datetime.utcnow().date()
        
        db.session.commit()
        flash(f'Statut de la sous-action modifié: {ancien_statut} → {nouveau_statut}', 'success')
    else:
        flash('Statut invalide', 'error')
    
    return redirect(url_for('detail_plan_action', plan_id=sous_action.plan_action_id))
from datetime import datetime
from flask import render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user

@app.route('/audit/<int:audit_id>/gerer-equipe', methods=['POST'])
@login_required
def gerer_equipe_audit(audit_id):
    """Gérer l'équipe d'audit - Version corrigée"""
    from models import Audit, db  # ✅ Correction: models au lieu de app.models
    
    # Vérifier les permissions
    if not current_user.is_authenticated:
        flash('Vous devez être connecté', 'danger')
        return redirect(url_for('login'))
    
    audit = Audit.query.get_or_404(audit_id)
    
    # Vérifier que l'utilisateur a le droit de modifier cet audit
    if current_user.role not in ['admin', 'manager', 'auditeur'] and current_user.id != audit.created_by:
        flash('Vous n\'avez pas les permissions nécessaires', 'danger')
        return redirect(url_for('detail_audit', id=audit_id))
    
    # 1. Gérer les utilisateurs existants
    utilisateurs_existants = request.form.getlist('utilisateurs_existants[]')
    
    # Convertir en chaîne CSV
    if utilisateurs_existants:
        # Vérifier que les IDs sont valides
        ids_valides = []
        for user_id in utilisateurs_existants:
            try:
                ids_valides.append(str(int(user_id)))
            except ValueError:
                continue
        
        audit.equipe_audit_ids = ','.join(ids_valides) if ids_valides else ''
    else:
        audit.equipe_audit_ids = ''
    
    # 2. Gérer les membres externes
    membres_externes = []
    i = 0
    
    # Parcourir tous les membres externes du formulaire
    while True:
        nom_key = f'membres_externes[{i}][nom]'
        if nom_key not in request.form:
            break
        
        prenom = request.form.get(f'membres_externes[{i}][prenom]', '').strip()
        nom = request.form.get(nom_key, '').strip()
        email = request.form.get(f'membres_externes[{i}][email]', '').strip()
        fonction = request.form.get(f'membres_externes[{i}][fonction]', '').strip()
        organisation = request.form.get(f'membres_externes[{i}][organisation]', '').strip()
        
        # Validation
        if nom and prenom and email and '@' in email:
            membre = {
                'nom': nom,
                'prenom': prenom,
                'email': email,
                'fonction': fonction,
                'organisation': organisation
            }
            membres_externes.append(membre)
        
        i += 1
    
    # Mettre à jour l'audit
    audit.membres_externes = membres_externes
    audit.updated_at = datetime.utcnow()
    
    try:
        db.session.commit()
        flash('Équipe d\'audit mise à jour avec succès', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la mise à jour: {str(e)}', 'danger')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/audit/<int:audit_id>/supprimer-membre-externe', methods=['POST'])
@login_required
def supprimer_membre_externe_audit(audit_id):
    """Supprimer un membre externe"""
    from models import Audit, db  # ✅ Correction: models au lieu de app.models
    
    audit = Audit.query.get_or_404(audit_id)
    
    # Vérifier les permissions
    if current_user.role not in ['admin', 'manager', 'auditeur'] and current_user.id != audit.created_by:
        flash('Vous n\'avez pas les permissions nécessaires', 'danger')
        return redirect(url_for('detail_audit', id=audit_id))
    
    membre_index = request.form.get('membre_index', type=int)
    
    if membre_index is None:
        flash('Index du membre manquant', 'danger')
        return redirect(url_for('detail_audit', id=audit_id))
    
    if not audit.membres_externes:
        flash('Aucun membre externe à supprimer', 'warning')
        return redirect(url_for('detail_audit', id=audit_id))
    
    if 0 <= membre_index < len(audit.membres_externes):
        membre_supprime = audit.membres_externes.pop(membre_index)
        db.session.commit()
        flash(f'Membre {membre_supprime.get("nom", "")} {membre_supprime.get("prenom", "")} supprimé', 'success')
    else:
        flash('Index du membre invalide', 'danger')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/audit/<int:audit_id>/supprimer-utilisateur-equipe', methods=['POST'])
@login_required
def supprimer_utilisateur_equipe(audit_id):
    """Supprimer un utilisateur de l'équipe"""
    from models import Audit, User, db  # ✅ Correction: models au lieu de app.models
    
    audit = Audit.query.get_or_404(audit_id)
    
    # Vérifier les permissions
    if current_user.role not in ['admin', 'manager', 'auditeur'] and current_user.id != audit.created_by:
        flash('Vous n\'avez pas les permissions nécessaires', 'danger')
        return redirect(url_for('detail_audit', id=audit_id))
    
    user_id = request.form.get('user_id', type=int)
    
    if user_id is None:
        flash('ID utilisateur manquant', 'danger')
        return redirect(url_for('detail_audit', id=audit_id))
    
    if not audit.equipe_audit_ids:
        flash('Équipe vide', 'warning')
        return redirect(url_for('detail_audit', id=audit_id))
    
    try:
        # Convertir la chaîne en liste
        ids = [id.strip() for id in audit.equipe_audit_ids.split(',') if id.strip()]
        user_id_str = str(user_id)
        
        if user_id_str in ids:
            ids.remove(user_id_str)
            
            # Mettre à jour
            if ids:
                audit.equipe_audit_ids = ','.join(ids)
            else:
                audit.equipe_audit_ids = ''
            
            db.session.commit()
            
            # Récupérer le nom de l'utilisateur
            user = User.query.get(user_id)
            if user:
                nom = f"{user.prenom or ''} {user.nom or user.username}".strip()
                flash(f'Utilisateur {nom} supprimé de l\'équipe', 'success')
            else:
                flash(f'Utilisateur ID {user_id} supprimé de l\'équipe', 'success')
        else:
            flash('Utilisateur non trouvé dans l\'équipe', 'warning')
            
    except Exception as e:
        flash(f'Erreur lors de la suppression: {str(e)}', 'danger')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/audit/<int:audit_id>/plan-action/nouveau', methods=['POST'])
@csrf.exempt
@login_required
def nouvel_plan_action(audit_id):
    """Créer un nouveau plan d'action pour un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    try:
        # Récupérer les données du formulaire
        nom = request.form.get('nom', '').strip()
        description = request.form.get('description', '').strip()
        date_debut = request.form.get('date_debut')
        date_fin_prevue = request.form.get('date_fin_prevue')
        responsable_id = request.form.get('responsable_id')
        
        # Validation
        if not nom:
            flash('Le nom du plan est requis', 'error')
            return redirect(url_for('detail_audit', id=audit_id))
        
        # Générer une référence
        dernier_plan = PlanAction.query.filter_by(audit_id=audit_id)\
                                       .order_by(PlanAction.id.desc())\
                                       .first()
        reference = f"PA-{audit.reference}-{(dernier_plan.id + 1) if dernier_plan else 1:03d}"
        
        # Créer le plan d'action
        plan_action = PlanAction(
            reference=reference,
            nom=nom,
            description=description,
            audit_id=audit_id,
            date_debut=datetime.strptime(date_debut, '%Y-%m-%d').date() if date_debut else None,
            date_fin_prevue=datetime.strptime(date_fin_prevue, '%Y-%m-%d').date() if date_fin_prevue else None,
            responsable_id=int(responsable_id) if responsable_id else None,
            statut='en_attente',
            created_by=current_user.id
        )
        
        db.session.add(plan_action)
        db.session.commit()
        
        flash('Plan d\'action créé avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la création: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/sous-action/<int:sous_action_id>/supprimer', methods=['POST'])
@csrf.exempt
@login_required
def supprimer_sous_action(sous_action_id):
    """Supprimer une sous-action"""
    sous_action = SousAction.query.get_or_404(sous_action_id)
    plan_id = sous_action.plan_action_id
    
    try:
        db.session.delete(sous_action)
        db.session.commit()
        flash('Sous-action supprimée avec succès', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('detail_plan_action', plan_id=plan_id))


@app.route('/audit/<int:audit_id>/rapport/complet')
@login_required
def rapport_audit_complet(audit_id):
    """Générer un rapport d'audit complet"""
    audit = Audit.query.get_or_404(audit_id)
    rapport = generer_rapport_audit_complet(audit_id)
    
    return render_template(
        'audit/rapport_complet.html',
        audit=audit,
        rapport=rapport,
        datetime=datetime,  # ← AJOUTER CETTE LIGNE
        now=datetime.now    # ← AJOUTER CETTE LIGNE
    )

@app.route('/matrice-maturite/<int:matrice_id>/modifier', methods=['POST'])
@csrf.exempt
@login_required
def modifier_matrice_maturite(matrice_id):
    """Modifier une matrice de maturité"""
    matrice = MatriceMaturite.query.get_or_404(matrice_id)
    
    try:
        # Récupérer les données du formulaire
        matrice.exigence = request.form.get('exigence', '').strip()
        matrice.niveau_conformite = request.form.get('niveau_conformite', '')
        matrice.commentaire = request.form.get('commentaire', '').strip()
        
        # Validation basique
        if not matrice.exigence or not matrice.niveau_conformite:
            flash('L\'exigence et le niveau de conformité sont requis', 'error')
            return redirect(url_for('matrice_maturite_audit', audit_id=matrice.audit_id))
        
        db.session.commit()
        flash('Exigence modifiée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la modification: {str(e)}', 'error')
    
    return redirect(url_for('matrice_maturite_audit', audit_id=matrice.audit_id))

@app.route('/matrice-maturite/<int:matrice_id>/supprimer', methods=['POST'])
@csrf.exempt
@login_required
def supprimer_matrice_maturite(matrice_id):
    """Supprimer une matrice de maturité"""
    matrice = MatriceMaturite.query.get_or_404(matrice_id)
    audit_id = matrice.audit_id
    
    try:
        db.session.delete(matrice)
        db.session.commit()
        flash('Exigence supprimée de la matrice avec succès', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression: {str(e)}', 'error')
    
    return redirect(url_for('matrice_maturite_audit', audit_id=audit_id))


# ============================
# ROUTES POUR CONSTATATIONS
# ============================
@app.route('/audit/<int:audit_id>/recommandation/ajouter', methods=['POST'])
@csrf.exempt
@login_required
def ajouter_recommandation(audit_id):
    """Ajouter une recommandation à un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    try:
        # DEBUG: Afficher les données reçues
        print(f"🔍 Données POST reçues: {dict(request.form)}")
        
        # 1. Générer une référence UNIQUE
        # Compter le nombre de recommandations pour cet audit
        count_recos = Recommandation.query.filter_by(audit_id=audit_id).count()
        print(f"📊 Nombre de recommandations existantes: {count_recos}")
        
        # Extraire la partie numérique de la référence d'audit
        import re
        
        # Obtenir la référence de l'audit
        audit_ref = audit.reference if audit.reference else f"AUD-{audit_id:04d}"
        print(f"📝 Référence audit: {audit_ref}")
        
        # Trouver le prochain numéro de recommandation
        # Chercher la dernière recommandation pour cet audit
        derniere_reco = Recommandation.query.filter_by(audit_id=audit_id).order_by(Recommandation.id.desc()).first()
        
        if derniere_reco and derniere_reco.reference:
            # Essayer d'extraire le numéro de la dernière référence
            match = re.search(r'REC-.*-(\d+)', derniere_reco.reference)
            if match:
                last_num = int(match.group(1))
                next_num = last_num + 1
            else:
                next_num = count_recos + 1
        else:
            next_num = 1
        
        # Créer la nouvelle référence
        nouvelle_ref = f"REC-{audit_ref}-{next_num:03d}"
        print(f"✅ Nouvelle référence générée: {nouvelle_ref}")
        
        # 2. Valider les données requises
        description = request.form.get('description', '').strip()
        if not description:
            flash('La description est requise', 'error')
            return redirect(url_for('detail_audit', id=audit_id))
        
        # 3. Traiter les champs optionnels
        constatation_id = request.form.get('constatation_id')
        risque_id = request.form.get('risque_id')
        responsable_id = request.form.get('responsable_id')
        
        # Convertir en int si possible
        constatation_id = int(constatation_id) if constatation_id and constatation_id.isdigit() else None
        risque_id = int(risque_id) if risque_id and risque_id.isdigit() else None
        responsable_id = int(responsable_id) if responsable_id and responsable_id.isdigit() else None
        
        # 4. Traiter la date d'échéance
        date_echeance = None
        date_echeance_str = request.form.get('date_echeance')
        if date_echeance_str:
            try:
                date_echeance = datetime.strptime(date_echeance_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Format de date invalide', 'warning')
                # Date par défaut: 30 jours à partir d'aujourd'hui
                date_echeance = datetime.utcnow().date() + timedelta(days=30)
        
        # 5. Créer la recommandation avec TOUS les champs requis
        recommandation = Recommandation(
            reference=nouvelle_ref,  # CHAMP OBLIGATOIRE
            description=description,
            type_recommandation=request.form.get('type_recommandation', 'corrective'),
            categorie=request.form.get('categorie', ''),
            delai_mise_en_oeuvre=request.form.get('delai_mise_en_oeuvre', ''),
            date_echeance=date_echeance,
            urgence=int(request.form.get('urgence', 3)),
            impact_operationnel=int(request.form.get('impact_operationnel', 3)),
            statut='a_traiter',
            audit_id=audit_id,
            constatation_id=constatation_id,
            risque_id=risque_id,
            responsable_id=responsable_id,
            created_by=current_user.id,
            taux_avancement=0  # Valeur par défaut
        )
        
        # 6. Calculer le score de priorité
        recommandation.score_priorite = recommandation.calculer_score_priorite()
        
        print(f"💾 Sauvegarde recommandation: {recommandation.reference}")
        
        # 7. Sauvegarder
        db.session.add(recommandation)
        db.session.commit()
        
        flash(f'Recommandation {recommandation.reference} ajoutée avec succès', 'success')
        
    except ValueError as e:
        db.session.rollback()
        print(f"❌ Erreur ValueError: {str(e)}")
        flash(f'Erreur de conversion: {str(e)}', 'error')
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur inattendue: {str(e)}")
        import traceback
        traceback.print_exc()  # Pour le débogage complet
        flash(f'Erreur lors de l\'ajout: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/recommandation/<int:recommandation_id>/modifier', methods=['POST'])
@csrf.exempt
@login_required
def modifier_recommandation(recommandation_id):
    """Modifier une recommandation complètement"""
    recommandation = Recommandation.query.get_or_404(recommandation_id)
    
    try:
        # Mettre à jour tous les champs
        recommandation.description = request.form.get('description', '').strip()
        recommandation.type_recommandation = request.form.get('type_recommandation', 'corrective')
        recommandation.categorie = request.form.get('categorie', '')
        recommandation.delai_mise_en_oeuvre = request.form.get('delai_mise_en_oeuvre', '')
        
        # Date d'échéance
        date_echeance = request.form.get('date_echeance')
        recommandation.date_echeance = datetime.strptime(date_echeance, '%Y-%m-%d').date() if date_echeance else None
        
        # Urgence et impact
        recommandation.urgence = int(request.form.get('urgence', 3))
        recommandation.impact_operationnel = int(request.form.get('impact_operationnel', 3))
        
        # Statut et taux d'avancement - IMPORTANT: lier les deux
        nouveau_statut = request.form.get('statut', 'a_traiter')
        recommandation.statut = nouveau_statut
        
        # Taux d'avancement
        taux_avancement_str = request.form.get('taux_avancement')
        if taux_avancement_str and taux_avancement_str.isdigit():
            nouveau_taux = int(taux_avancement_str)
            recommandation.taux_avancement = nouveau_taux
            
            # Si le statut est "termine", forcer 100%
            if nouveau_statut == 'termine':
                recommandation.taux_avancement = 100
            # Si 100% et pas encore terminé, marquer comme terminé
            elif nouveau_taux == 100 and nouveau_statut != 'termine':
                recommandation.statut = 'termine'
        
        # Responsable
        responsable_id = request.form.get('responsable_id')
        recommandation.responsable_id = int(responsable_id) if responsable_id and responsable_id.isdigit() else None
        
        # Risque associé
        risque_id = request.form.get('risque_id')
        recommandation.risque_id = int(risque_id) if risque_id and risque_id.isdigit() else None
        
        # Recalculer le score de priorité
        recommandation.score_priorite = recommandation.calculer_score_priorite()
        
        # Mettre à jour la date de modification
        recommandation.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash('Recommandation modifiée avec succès', 'success')
        
    except ValueError as e:
        db.session.rollback()
        flash(f'Erreur de valeur: {str(e)}', 'error')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la modification: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=recommandation.audit_id))

@app.route('/recommandation/<int:recommandation_id>/changer-statut', methods=['POST'])
@csrf.exempt
@login_required
def changer_statut_recommandation(recommandation_id):
    """Changer le statut et le taux d'avancement d'une recommandation"""
    recommandation = Recommandation.query.get_or_404(recommandation_id)
    nouveau_statut = request.form.get('statut')
    
    if nouveau_statut in ['a_traiter', 'en_cours', 'termine', 'retarde']:
        ancien_statut = recommandation.statut
        recommandation.statut = nouveau_statut
        
        # Gérer le taux d'avancement en fonction du statut
        taux_avancement = request.form.get('taux_avancement')
        if taux_avancement and taux_avancement.isdigit():
            recommandation.taux_avancement = int(taux_avancement)
        
        # Si terminé, forcer 100%
        if nouveau_statut == 'termine':
            recommandation.taux_avancement = 100
        # Si 100% et pas encore terminé, marquer comme terminé
        elif recommandation.taux_avancement == 100 and nouveau_statut != 'termine':
            recommandation.statut = 'termine'
        
        recommandation.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash(f'Statut modifié: {ancien_statut} → {nouveau_statut}', 'success')
    else:
        flash('Statut invalide', 'error')
    
    return redirect(url_for('detail_audit', id=recommandation.audit_id))

@app.route('/constatation/<int:constatation_id>/changer-statut', methods=['POST'])
@csrf.exempt
@login_required
def changer_statut_constatation(constatation_id):
    """Changer le statut d'une constatation"""
    constatation = Constatation.query.get_or_404(constatation_id)
    nouveau_statut = request.form.get('statut')
    
    if nouveau_statut in ['a_analyser', 'a_valider', 'en_action', 'clos']:
        ancien_statut = constatation.statut
        constatation.statut = nouveau_statut
        constatation.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash(f'Statut modifié: {ancien_statut} → {nouveau_statut}', 'success')
    else:
        flash('Statut invalide', 'error')
    
    return redirect(url_for('detail_audit', id=constatation.audit_id))


@app.route('/audit/<int:audit_id>/upload-fichier', methods=['POST'])
@login_required
def upload_fichier_audit(audit_id):
    """Uploader un fichier pour un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    if 'fichier' not in request.files:
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    fichier = request.files['fichier']
    
    if fichier.filename == '':
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_audit', id=audit_id))
    
    if fichier and allowed_file(fichier.filename):
        # Créer le dossier s'il n'existe pas
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        
        # Générer un nom de fichier unique
        filename = secure_filename(fichier.filename)
        unique_filename = f"{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{filename}"
        filepath = os.path.join(UPLOAD_FOLDER, unique_filename)
        
        # Sauvegarder le fichier
        fichier.save(filepath)
        
        # Créer une entrée dans le journal
        journaliser_action_audit(
            audit_id=audit.id,
            action_type='upload_fichier',
            user_id=current_user.id,
            details={
                'filename': filename,
                'unique_filename': unique_filename,
                'filepath': filepath
            }
        )
        
        flash(f'Fichier "{filename}" uploadé avec succès', 'success')
    else:
        flash('Type de fichier non autorisé', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/constatation/<int:constatation_id>/upload-preuve', methods=['POST'])
@login_required
def upload_preuve_constatation(constatation_id):
    """Uploader une preuve pour une constatation"""
    constatation = Constatation.query.get_or_404(constatation_id)
    
    if 'preuve' not in request.files:
        flash('Aucun fichier sélectionné', 'error')
        return redirect(url_for('detail_audit', id=constatation.audit_id))
    
    preuve = request.files['preuve']
    
    if preuve and allowed_file(preuve.filename):
        # Créer le dossier
        os.makedirs('static/uploads/preuves', exist_ok=True)
        
        # Sauvegarder le fichier
        filename = secure_filename(preuve.filename)
        unique_filename = f"preuve_{constatation_id}_{filename}"
        filepath = os.path.join('static/uploads/preuves', unique_filename)
        preuve.save(filepath)
        
        # Mettre à jour la constatation
        if constatation.preuves:
            constatation.preuves += f",{unique_filename}"
        else:
            constatation.preuves = unique_filename
        
        constatation.updated_at = datetime.utcnow()
        db.session.commit()
        
        flash('Preuve uploadée avec succès', 'success')
    
    return redirect(url_for('detail_audit', id=constatation.audit_id))
@app.route('/constatation/<int:constatation_id>/modifier', methods=['POST'])
@csrf.exempt
@login_required
def modifier_constatation(constatation_id):
    """Modifier une constatation"""
    constatation = Constatation.query.get_or_404(constatation_id)
    
    try:
        constatation.description = request.form.get('description', '').strip()
        constatation.type_constatation = request.form.get('type_constatation', 'observation')
        constatation.gravite = request.form.get('gravite', 'moyenne')
        constatation.criticite = request.form.get('criticite', 'mineure')
        constatation.processus_concerne = request.form.get('processus_concerne', '')
        constatation.cause_racine = request.form.get('cause_racine', '')
        constatation.statut = request.form.get('statut', 'a_analyser')
        constatation.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash('Constatation modifiée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la modification: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=constatation.audit_id))

@app.route('/audit/<int:audit_id>/constatation/ajouter', methods=['POST'])
@csrf.exempt
@login_required
def ajouter_constatation(audit_id):
    """Ajouter une constatation à un audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    try:
        # Générer référence
        dernier_constat = Constatation.query.filter_by(audit_id=audit_id)\
                                           .order_by(Constatation.id.desc())\
                                           .first()
        nouvelle_ref = f"CON-{audit.reference}-{(dernier_constat.id + 1) if dernier_constat else 1:03d}"
        
        constatation = Constatation(
            reference=nouvelle_ref,
            description=request.form.get('description', '').strip(),
            type_constatation=request.form.get('type_constatation', 'observation'),
            gravite=request.form.get('gravite', 'moyenne'),
            criticite=request.form.get('criticite', 'mineure'),
            processus_concerne=request.form.get('processus_concerne', ''),
            cause_racine=request.form.get('cause_racine', ''),
            statut='a_analyser',
            audit_id=audit_id,
            created_by=current_user.id,
            risque_id=request.form.get('risque_id') if request.form.get('risque_id') else None
        )
        
        db.session.add(constatation)
        db.session.commit()
        
        flash('Constatation ajoutée avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de l\'ajout: {str(e)}', 'error')
    
    return redirect(url_for('detail_audit', id=audit_id))

@app.route('/plan-action/<int:plan_id>/modifier', methods=['POST'])
@csrf.exempt
@login_required
def modifier_plan_action(plan_id):
    """Modifier les informations d'un plan d'action"""
    plan_action = PlanAction.query.get_or_404(plan_id)
    
    try:
        # Récupérer les données du formulaire
        plan_action.nom = request.form.get('nom', '').strip()
        plan_action.description = request.form.get('description', '').strip()
        
        # Dates
        date_debut = request.form.get('date_debut')
        date_fin_prevue = request.form.get('date_fin_prevue')
        
        if date_debut:
            plan_action.date_debut = datetime.strptime(date_debut, '%Y-%m-%d').date()
        if date_fin_prevue:
            plan_action.date_fin_prevue = datetime.strptime(date_fin_prevue, '%Y-%m-%d').date()
        
        # Responsable
        responsable_id = request.form.get('responsable_id')
        plan_action.responsable_id = int(responsable_id) if responsable_id else None
        
        # Pourcentage
        pourcentage = request.form.get('pourcentage_realisation')
        if pourcentage:
            plan_action.pourcentage_realisation = int(pourcentage)
        
        plan_action.updated_at = datetime.utcnow()
        db.session.commit()
        
        flash('Plan d\'action modifié avec succès', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la modification: {str(e)}', 'error')
    
    return redirect(url_for('detail_plan_action', plan_id=plan_id))

@app.route('/audit/rapports/comparaison')
@login_required
def rapport_comparaison_audits():
    """Rapport de comparaison entre audits"""
    audits = Audit.query.filter_by(is_archived=False).all()
    
    # Calculer les statistiques pour la comparaison
    comparaison_data = []
    
    for audit in audits:
        stats = {
            'audit': audit,
            'nb_constatations': len(audit.constatations),
            'nb_recommandations': len(audit.recommandations),
            'nb_plans_action': len(audit.plans_action),
            'taux_realisation': audit.taux_realisation_recommandations,
            'score_global': audit.score_global
        }
        comparaison_data.append(stats)
    
    return render_template('audit/rapport_comparaison.html', 
                         audits=audits,
                         comparaison_data=comparaison_data)



@app.route('/api/audit/<int:audit_id>/timeline')
@login_required
def api_timeline_audit(audit_id):
    """API pour la timeline de l'audit"""
    audit = Audit.query.get_or_404(audit_id)
    
    timeline = []
    
    # Date de création
    timeline.append({
        'date': audit.created_at.isoformat(),
        'type': 'creation',
        'title': 'Audit créé',
        'description': f'Audit {audit.reference} créé par {audit.created_by_user.username if audit.created_by_user else "Système"}'
    })
    
    # Constatations
    for constat in audit.constatations:
        timeline.append({
            'date': constat.created_at.isoformat(),
            'type': 'constatation',
            'title': f'Constatation {constat.reference}',
            'description': constat.description[:100] + '...' if len(constat.description) > 100 else constat.description
        })
    
    # Recommandations
    for reco in audit.recommandations:
        timeline.append({
            'date': reco.created_at.isoformat(),
            'type': 'recommandation',
            'title': f'Recommandation',
            'description': reco.description[:100] + '...' if len(reco.description) > 100 else reco.description
        })
    
    # Trier par date
    timeline.sort(key=lambda x: x['date'])
    
    return jsonify({'timeline': timeline})



@app.route('/audit/<int:audit_id>/matrice-maturite/ajouter', methods=['POST'])
@csrf.exempt
@login_required
def ajouter_matrice_maturite(audit_id):
    """Ajouter une matrice de maturité"""
    audit = Audit.query.get_or_404(audit_id)
    
    form = MatriceMaturiteForm()
    
    # Préparer les choix pour le formulaire si nécessaire
    # form.nom_du_champ.choices = [...]
    
    if form.validate_on_submit():
        matrice = MatriceMaturite(
            audit_id=audit_id,
            axe=form.axe.data,
            critere=form.critere.data,
            niveau_maturite=form.niveau_maturite.data,
            commentaire=form.commentaire.data,
            poids=form.poids.data or 1.0,
            created_by=current_user.id
        )
        
        db.session.add(matrice)
        db.session.commit()
        
        flash('Matrice de maturité ajoutée avec succès', 'success')
    else:
        # Afficher les erreurs de validation
        for field, errors in form.errors.items():
            for error in errors:
                flash(f'Erreur {field}: {error}', 'error')
    
    return redirect(url_for('matrice_maturite_audit', audit_id=audit_id))

# ============================================================================
# ROUTES POUR LA GESTION DES FICHIERS (SUPPRESSION ET MODIFICATION)
# ============================================================================

@app.route('/delete/file/<path:filename>', methods=['POST'])
@csrf.exempt
@login_required
def delete_file(filename):
    """Supprimer un fichier"""
    try:
        # Déterminer le type de fichier et le dossier
        if filename.startswith('preuve_'):
            upload_folder = 'static/uploads/preuves'
        elif filename.startswith('audit_'):
            upload_folder = 'static/uploads/audits'
        else:
            upload_folder = 'static/uploads'
        
        file_path = os.path.join(upload_folder, filename)
        
        # Vérifier si le fichier existe
        if not os.path.exists(file_path):
            return jsonify({'success': False, 'message': 'Fichier non trouvé'}), 404
        
        # Supprimer le fichier
        os.remove(file_path)
        
        # Journaliser l'action
        if current_user.is_authenticated:
            print(f"🗑️ Fichier supprimé: {filename} par {current_user.username}")
        
        return jsonify({'success': True, 'message': 'Fichier supprimé avec succès'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/delete/constatation-preuve/<int:constatation_id>/<path:filename>', methods=['POST'])
@csrf.exempt
@login_required
def delete_constatation_preuve(constatation_id, filename):
    """Supprimer une preuve d'une constatation"""
    constatation = Constatation.query.get_or_404(constatation_id)
    
    try:
        # Chemin du fichier
        upload_folder = 'static/uploads/preuves'
        file_path = os.path.join(upload_folder, filename)
        
        # Vérifier si le fichier existe
        if not os.path.exists(file_path):
            return jsonify({'success': False, 'message': 'Fichier non trouvé'}), 404
        
        # Supprimer le fichier physique
        os.remove(file_path)
        
        # Supprimer de la liste des preuves de la constatation
        if constatation.preuves:
            preuves_list = constatation.get_preuves_list
            preuves_list = [p for p in preuves_list if p != filename]
            constatation.preuves = ','.join(preuves_list) if preuves_list else None
            
            constatation.updated_at = datetime.utcnow()
            db.session.commit()
        
        # Journaliser
        journaliser_action_audit(
            audit_id=constatation.audit_id,
            action_type='delete_preuve_constatation',
            user_id=current_user.id,
            details={'filename': filename, 'constatation': constatation.reference}
        )
        
        return jsonify({'success': True, 'message': 'Preuve supprimée avec succès'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/rename/file/<path:old_filename>', methods=['POST'])
@csrf.exempt
@login_required
def rename_file(old_filename):
    """Renommer un fichier"""
    try:
        new_name = request.form.get('new_name', '').strip()
        if not new_name:
            return jsonify({'success': False, 'message': 'Nouveau nom requis'}), 400
        
        # Sécuriser le nouveau nom
        new_name = secure_filename(new_name)
        
        # Déterminer le dossier
        if old_filename.startswith('preuve_'):
            upload_folder = 'static/uploads/preuves'
        elif old_filename.startswith('audit_'):
            upload_folder = 'static/uploads/audits'
        else:
            upload_folder = 'static/uploads'
        
        old_path = os.path.join(upload_folder, old_filename)
        new_path = os.path.join(upload_folder, new_name)
        
        # Vérifier si l'ancien fichier existe
        if not os.path.exists(old_path):
            return jsonify({'success': False, 'message': 'Fichier non trouvé'}), 404
        
        # Vérifier si le nouveau nom existe déjà
        if os.path.exists(new_path):
            return jsonify({'success': False, 'message': 'Un fichier avec ce nom existe déjà'}), 400
        
        # Renommer le fichier
        os.rename(old_path, new_path)
        
        # Mettre à jour les références dans la base de données si nécessaire
        # (pour les preuves de constatations)
        if old_filename.startswith('preuve_'):
            # Trouver toutes les constatations qui référencent ce fichier
            constatations = Constatation.query.filter(
                Constatation.preuves.like(f'%{old_filename}%')
            ).all()
            
            for constatation in constatations:
                if constatation.preuves:
                    preuves_list = constatation.get_preuves_list
                    updated_list = []
                    for preuve in preuves_list:
                        if preuve == old_filename:
                            updated_list.append(new_name)
                        else:
                            updated_list.append(preuve)
                    
                    constatation.preuves = ','.join(updated_list)
                    constatation.updated_at = datetime.utcnow()
            
            db.session.commit()
        
        return jsonify({'success': True, 'message': 'Fichier renommé avec succès', 'new_name': new_name})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/replace/file/<path:filename>', methods=['POST'])
@csrf.exempt
@login_required
def replace_file(filename):
    """Remplacer un fichier existant par un nouveau"""
    try:
        if 'new_file' not in request.files:
            return jsonify({'success': False, 'message': 'Aucun fichier fourni'}), 400
        
        new_file = request.files['new_file']
        
        if new_file.filename == '':
            return jsonify({'success': False, 'message': 'Aucun fichier sélectionné'}), 400
        
        # Vérifier le type de fichier
        if not allowed_file(new_file.filename):
            return jsonify({'success': False, 'message': 'Type de fichier non autorisé'}), 400
        
        # Déterminer le dossier
        if filename.startswith('preuve_'):
            upload_folder = 'static/uploads/preuves'
        elif filename.startswith('audit_'):
            upload_folder = 'static/uploads/audits'
        else:
            upload_folder = 'static/uploads'
        
        old_path = os.path.join(upload_folder, filename)
        
        # Vérifier si l'ancien fichier existe
        if not os.path.exists(old_path):
            return jsonify({'success': False, 'message': 'Fichier original non trouvé'}), 404
        
        # Sauvegarder le chemin du fichier avant suppression
        file_dir = os.path.dirname(old_path)
        
        # Supprimer l'ancien fichier
        os.remove(old_path)
        
        # Sauvegarder le nouveau fichier avec le même nom
        new_file.save(old_path)
        
        return jsonify({'success': True, 'message': 'Fichier remplacé avec succès'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ========================
# ROUTES PRINCIPALES QUESTIONNAIRE
# ========================

@app.route('/questionnaires')
@login_required
def liste_questionnaires():
    """Liste des questionnaires"""
    questionnaires = Questionnaire.query.order_by(Questionnaire.date_creation.desc()).all()
    return render_template('questionnaire/liste.html', questionnaires=questionnaires)

@app.route('/questionnaires/nouveau', methods=['GET', 'POST'])
@csrf.exempt
@login_required
def nouveau_questionnaire():
    """Créer un nouveau questionnaire"""
    form = QuestionnaireForm()
    
    print(f"=== NOUVEAU QUESTIONNAIRE ===")
    print(f"Méthode: {request.method}")
    print(f"Form validé: {form.validate_on_submit()}")
    
    if request.method == 'POST':
        print("📝 Données POST reçues:")
        for key, value in request.form.items():
            print(f"  {key}: {value}")
    
    if form.validate_on_submit():
        print(f"✅ Formulaire validé")
        print(f"Données: {form.data}")
        
        try:
            # Vérifier si le code existe déjà
            questionnaire_existant = Questionnaire.query.filter_by(code=form.code.data).first()
            if questionnaire_existant:
                flash('Ce code est déjà utilisé. Veuillez en choisir un autre.', 'error')
                return render_template('questionnaire/nouveau.html', form=form)
            
            # Créer le nouveau questionnaire
            questionnaire = Questionnaire(
                titre=form.titre.data.strip(),
                description=form.description.data.strip() if form.description.data else None,
                code=form.code.data.strip().upper().replace(' ', '-'),
                instructions=form.instructions.data.strip() if form.instructions.data else None,
                est_actif=form.est_actif.data,
                est_public=form.est_public.data,
                date_debut=form.date_debut.data if form.date_debut.data else None,
                date_fin=form.date_fin.data if form.date_fin.data else None,
                temps_estime=form.temps_estime.data if form.temps_estime.data else None,
                redirection_url=form.redirection_url.data.strip() if form.redirection_url.data else None,
                autoriser_sauvegarde_partielle=form.autoriser_sauvegarde_partielle.data,
                afficher_barre_progression=form.afficher_barre_progression.data,
                afficher_numero_questions=form.afficher_numero_questions.data,
                randomiser_questions=form.randomiser_questions.data,
                randomiser_options=form.randomiser_options.data,
                limit_une_reponse=form.limit_une_reponse.data,
                collecter_email=form.collecter_email.data,
                collecter_nom=form.collecter_nom.data,
                notification_email=form.notification_email.data,
                email_notification=form.email_notification.data.strip() if form.email_notification.data else None,
                confirmation_message=form.confirmation_message.data.strip() if form.confirmation_message.data else None,
                created_by=current_user.id
            )
            
            db.session.add(questionnaire)
            db.session.commit()
            
            flash('Questionnaire créé avec succès! Vous pouvez maintenant ajouter des questions.', 'success')
            return redirect(url_for('editer_questionnaire', id=questionnaire.id))
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ Exception lors de la création: {str(e)}")
            import traceback
            print(traceback.format_exc())
            flash(f'Erreur lors de la création: {str(e)}', 'error')
    else:
        print(f"❌ Validation échouée")
        if form.errors:
            print(f"Erreurs de validation: {form.errors}")
            for field, errors in form.errors.items():
                for error in errors:
                    flash(f"{getattr(form, field).label.text}: {error}", 'error')
    
    # Si GET ou validation échouée
    return render_template('questionnaire/nouveau.html', form=form)

@app.route('/questionnaires/<int:id>')
@login_required
def editer_questionnaire(id):
    """Éditer un questionnaire"""
    questionnaire = Questionnaire.query.get_or_404(id)
    form_categorie = CategorieQuestionnaireForm()
    
    return render_template('questionnaire/editer.html', 
                         questionnaire=questionnaire,
                         form_categorie=form_categorie)


@app.route('/questionnaires/<int:id>/supprimer', methods=['POST'])
@csrf.exempt
@login_required
def supprimer_questionnaire(id):
    """Supprimer un questionnaire"""
    questionnaire = Questionnaire.query.get_or_404(id)
    
    db.session.delete(questionnaire)
    db.session.commit()
    
    flash('Questionnaire supprimé avec succès!', 'success')
    return redirect(url_for('liste_questionnaires'))


@app.route('/questionnaires/<int:id>/categorie', methods=['POST'])
@login_required
def ajouter_categorie_questionnaire(id):
    """Ajouter une catégorie au questionnaire"""
    questionnaire = Questionnaire.query.get_or_404(id)
    form = CategorieQuestionnaireForm()
    
    if form.validate_on_submit():
        # Vérifier si une catégorie avec le même titre existe déjà
        categorie_existante = QuestionnaireCategorie.query.filter_by(
            questionnaire_id=questionnaire.id,
            titre=form.titre.data
        ).first()
        
        if categorie_existante:
            flash('Une catégorie avec ce titre existe déjà.', 'warning')
            return redirect(url_for('editer_questionnaire', id=id))
        
        categorie = QuestionnaireCategorie(
            questionnaire_id=questionnaire.id,
            titre=form.titre.data,
            description=form.description.data,
            ordre=form.ordre.data
        )
        
        db.session.add(categorie)
        db.session.commit()
        
        flash('Catégorie ajoutée avec succès!', 'success')
    
    return redirect(url_for('editer_questionnaire', id=id))


@app.route('/categorie/<int:id>/question', methods=['POST'])
@login_required
def ajouter_question(id):
    """Ajouter une question à une catégorie"""
    categorie = QuestionnaireCategorie.query.get_or_404(id)
    
    # Créer un formulaire simple sans WTForms
    texte = request.form.get('texte')
    description = request.form.get('description', '')
    type_question = request.form.get('type', 'text')
    ordre = request.form.get('ordre', 0, type=int)
    est_obligatoire = request.form.get('est_obligatoire') == 'true'
    
    if not texte:
        flash('Le texte de la question est requis.', 'error')
        return redirect(url_for('editer_questionnaire', id=categorie.questionnaire_id))
    
    question = Question(
        categorie_id=categorie.id,
        texte=texte,
        description=description,
        type=type_question,
        ordre=ordre,
        est_obligatoire=est_obligatoire
    )
    
    db.session.add(question)
    db.session.commit()
    
    flash('Question ajoutée avec succès!', 'success')
    return redirect(url_for('editer_questionnaire', id=categorie.questionnaire_id))


@app.route('/question/<int:id>/option', methods=['POST'])
@login_required
def ajouter_option_question(id):
    """Ajouter une option à une question"""
    question = Question.query.get_or_404(id)
    form = OptionQuestionForm()
    
    if form.validate_on_submit():
        option = OptionQuestion(
            question_id=question.id,
            valeur=form.valeur.data,
            texte=form.texte.data,
            ordre=form.ordre.data,
            score=form.score.data,
            est_autre=form.est_autre.data
        )
        
        db.session.add(option)
        db.session.commit()
        
        flash('Option ajoutée avec succès!', 'success')
    
    return redirect(url_for('editer_questionnaire', id=question.categorie.questionnaire_id))


@app.route('/question/<int:id>/condition', methods=['POST'])
@login_required
def ajouter_condition_question(id):
    """Ajouter une condition à une question"""
    question = Question.query.get_or_404(id)
    form = ConditionQuestionForm()
    form.question_parent_id.choices = [(q.id, q.texte[:50]) 
                                     for q in Question.query.filter_by(categorie_id=question.categorie_id).all()]
    
    if form.validate_on_submit():
        condition = ConditionQuestion(
            question_id=question.id,
            question_parent_id=form.question_parent_id.data,
            operateur=form.operateur.data,
            valeur=form.valeur.data
        )
        
        db.session.add(condition)
        db.session.commit()
        
        flash('Condition ajoutée avec succès!', 'success')
    
    return redirect(url_for('editer_questionnaire', id=question.categorie.questionnaire_id))

@app.route('/questionnaires/<code>/repondre')
def questionnaire_public(code):
    """Page publique pour répondre au questionnaire"""
    questionnaire = Questionnaire.query.filter_by(code=code, est_actif=True).first_or_404()
    
    if not questionnaire.est_public:
        if not current_user.is_authenticated:
            flash('Ce questionnaire nécessite une authentification.', 'warning')
            return redirect(url_for('login', next=request.url))
    
    # Vérifier les dates
    now = datetime.utcnow()
    if questionnaire.date_debut and now < questionnaire.date_debut:
        flash('Ce questionnaire n\'est pas encore disponible.', 'warning')
        return redirect(url_for('index'))
    
    if questionnaire.date_fin and now > questionnaire.date_fin:
        flash('Ce questionnaire n\'est plus disponible.', 'warning')
        return redirect(url_for('index'))
    
    # Générer une session ID
    import uuid
    session_id = request.args.get('session_id') or str(uuid.uuid4())
    
    return render_template('questionnaire/repondre.html',
                         questionnaire=questionnaire,
                         session_id=session_id)



@app.route('/api/questionnaire/<int:id>/repondre', methods=['POST'])
def soumettre_reponse(id):
    """Soumettre une réponse complète au questionnaire"""
    try:
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Content-Type must be application/json'}), 400
            
        data = request.get_json()
        
        questionnaire = Questionnaire.query.get_or_404(id)
        session_id = data.get('session_id')
        
        if not session_id:
            return jsonify({'success': False, 'error': 'session_id requis'}), 400
        
        # Créer ou récupérer la réponse
        reponse = ReponseQuestionnaire.query.filter_by(
            questionnaire_id=id,
            session_id=session_id
        ).first()
        
        if not reponse:
            reponse = ReponseQuestionnaire(
                questionnaire_id=id,
                session_id=session_id,
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string,
                email_repondant=data.get('email'),
                nom_repondant=data.get('nom'),
                statut='en_cours'
            )
            db.session.add(reponse)
        
        db.session.flush()
        
        # Enregistrer les réponses
        reponses = data.get('reponses', {})
        for q_id_str, reponse_data in reponses.items():
            try:
                question_id = int(q_id_str)
                question = Question.query.get(question_id)
                if not question:
                    continue
                
                # Vérifier si une réponse existe déjà
                reponse_q = ReponseQuestion.query.filter_by(
                    reponse_questionnaire_id=reponse.id,
                    question_id=question.id
                ).first()
                
                if not reponse_q:
                    reponse_q = ReponseQuestion(
                        reponse_questionnaire_id=reponse.id,
                        question_id=question.id
                    )
                    db.session.add(reponse_q)
                
                # Sauvegarder selon le type de question
                if question.type in ['text', 'textarea', 'email', 'radio', 'select', 'yesno']:
                    reponse_q.valeur_texte = str(reponse_data) if reponse_data is not None else None
                elif question.type in ['number', 'rating', 'range']:
                    if reponse_data is not None and reponse_data != '':
                        try:
                            reponse_q.valeur_numerique = float(reponse_data)
                        except (ValueError, TypeError):
                            reponse_q.valeur_numerique = None
                    else:
                        reponse_q.valeur_numerique = None
                elif question.type == 'date':
                    if reponse_data:
                        try:
                            reponse_q.valeur_date = datetime.fromisoformat(reponse_data.replace('Z', '+00:00'))
                        except (ValueError, TypeError):
                            reponse_q.valeur_date = None
                    else:
                        reponse_q.valeur_date = None
                elif question.type == 'checkbox':
                    # Pour les cases à cocher multiples
                    if isinstance(reponse_data, list):
                        # Supprimer les anciennes options
                        ReponseOption.query.filter_by(reponse_question_id=reponse_q.id).delete()
                        
                        # Ajouter les nouvelles options
                        for opt_id in reponse_data:
                            if opt_id:
                                try:
                                    reponse_option = ReponseOption(
                                        reponse_question_id=reponse_q.id,
                                        option_id=int(opt_id)
                                    )
                                    db.session.add(reponse_option)
                                except (ValueError, TypeError):
                                    continue
            except Exception as e:
                print(f"Erreur traitement question {q_id_str}: {str(e)}")
                continue
        
        # Mettre à jour le statut
        statut = data.get('statut', 'en_cours')
        reponse.statut = statut
        if statut == 'complet':
            reponse.date_fin = datetime.utcnow()
            if reponse.date_debut:
                reponse.duree = int((reponse.date_fin - reponse.date_debut).total_seconds())
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Réponse sauvegardée'})
        
    except Exception as e:
        db.session.rollback()
        print(f"Erreur soumettre_reponse: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/questionnaire/<int:id>/reponses/<session_id>')
def api_get_responses(id, session_id):
    """API: Récupérer les réponses d'une session"""
    try:
        reponse = ReponseQuestionnaire.query.filter_by(
            questionnaire_id=id,
            session_id=session_id
        ).first()
        
        if not reponse:
            return jsonify([])
        
        reponses_data = []
        for rep in reponse.reponses:
            rep_data = {
                'question_id': rep.question_id,
                'valeur_texte': rep.valeur_texte,
                'valeur_numerique': rep.valeur_numerique
            }
            
            # Pour les questions à choix multiples
            if rep.question and rep.question.type == 'checkbox' and rep.options_selectionnees:
                rep_data['options'] = [ro.option_id for ro in rep.options_selectionnees]
            
            reponses_data.append(rep_data)
        
        return jsonify(reponses_data)
        
    except Exception as e:
        print(f"Erreur api_get_responses: {str(e)}")
        return jsonify([])

@app.route('/questionnaires/<int:id>/reponses')
@login_required
def voir_reponses_questionnaire(id):
    """Voir les réponses d'un questionnaire avec filtres"""
    questionnaire = Questionnaire.query.get_or_404(id)
    
    # Récupérer les paramètres de filtrage
    statut = request.args.get('statut')
    date_debut = request.args.get('date_debut')
    date_fin = request.args.get('date_fin')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    # Construire la requête avec filtres
    query = ReponseQuestionnaire.query.filter_by(questionnaire_id=id)
    
    if statut:
        query = query.filter_by(statut=statut)
    
    if date_debut:
        try:
            date_obj = datetime.strptime(date_debut, '%Y-%m-%d')
            query = query.filter(ReponseQuestionnaire.date_debut >= date_obj)
        except ValueError:
            pass
    
    if date_fin:
        try:
            date_obj = datetime.strptime(date_fin, '%Y-%m-%d')
            # Ajouter un jour pour inclure toute la journée
            date_obj = date_obj + timedelta(days=1)
            query = query.filter(ReponseQuestionnaire.date_debut <= date_obj)
        except ValueError:
            pass
    
    # Pagination
    reponses_paginated = query.order_by(ReponseQuestionnaire.date_debut.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Statistiques
    total_reponses = query.count()
    reponses_completes = query.filter_by(statut='complet').count()
    reponses_en_cours = query.filter_by(statut='en_cours').count()
    reponses_abandonnees = query.filter_by(statut='abandonne').count()
    
    return render_template('questionnaire/reponses.html',
                         questionnaire=questionnaire,
                         reponses=reponses_paginated.items,
                         page=page,
                         total_pages=reponses_paginated.pages,
                         has_next=reponses_paginated.has_next,
                         has_prev=reponses_paginated.has_prev,
                         total_reponses=total_reponses,
                         reponses_completes=reponses_completes,
                         reponses_en_cours=reponses_en_cours,
                         reponses_abandonnees=reponses_abandonnees)


@app.route('/reponse/<int:id>')
@login_required
def detail_reponse(id):
    """Détail d'une réponse"""
    reponse = ReponseQuestionnaire.query.get_or_404(id)
    
    return render_template('questionnaire/detail_reponse.html',
                         reponse=reponse)


@app.route('/questionnaires/<int:id>/stats')
@login_required
def statistiques_questionnaire(id):
    """Afficher les statistiques d'un questionnaire"""
    questionnaire = Questionnaire.query.get_or_404(id)
    
    # Récupérer toutes les réponses
    reponses = ReponseQuestionnaire.query.filter_by(
        questionnaire_id=id
    ).all()
    
    # Calculer les statistiques de base
    total_reponses = len(reponses)
    reponses_completes = sum(1 for r in reponses if r.statut == 'complet')
    
    stats = {
        'total_reponses': total_reponses,
        'reponses_completes': reponses_completes,
        'taux_completion': (reponses_completes / total_reponses * 100) if total_reponses > 0 else 0
    }
    
    # Statistiques par question
    questions_stats = []
    for categorie in questionnaire.categories:
        for question in categorie.questions:
            # Récupérer les réponses pour cette question
            reponses_question = ReponseQuestion.query.join(ReponseQuestionnaire).filter(
                ReponseQuestionnaire.questionnaire_id == id,
                ReponseQuestion.question_id == question.id
            ).all()
            
            total = len(reponses_question)
            details = None
            
            if total > 0:
                if question.type in ['radio', 'select', 'checkbox']:
                    # Distribution des options
                    distribution = {}
                    for rep in reponses_question:
                        if rep.valeur_texte:
                            distribution[rep.valeur_texte] = distribution.get(rep.valeur_texte, 0) + 1
                    details = distribution
                
                elif question.type == 'number':
                    # Statistiques numériques
                    valeurs = [r.valeur_numerique for r in reponses_question if r.valeur_numerique is not None]
                    if valeurs:
                        details = {
                            'moyenne': sum(valeurs) / len(valeurs),
                            'min': min(valeurs),
                            'max': max(valeurs),
                            'median': sorted(valeurs)[len(valeurs) // 2] if valeurs else 0
                        }
            
            # Type d'affichage
            type_display_map = {
                'text': 'Texte court',
                'textarea': 'Texte long',
                'radio': 'Choix unique',
                'checkbox': 'Choix multiple',
                'select': 'Liste déroulante',
                'date': 'Date',
                'email': 'Email',
                'number': 'Nombre',
                'range': 'Échelle',
                'rating': 'Évaluation',
                'yesno': 'Oui/Non'
            }
            
            questions_stats.append({
                'question': question.texte[:100] + ('...' if len(question.texte) > 100 else ''),
                'type': question.type,
                'type_display': type_display_map.get(question.type, question.type),
                'total_reponses': total,
                'details': details
            })
    
    return render_template('questionnaire/stats.html',
                         questionnaire=questionnaire,
                         stats=stats,
                         questions_stats=questions_stats)


@app.route('/questionnaires/<int:id>/export', methods=['GET', 'POST'])
@login_required
def exporter_questionnaire(id):
    """Exporter les données du questionnaire"""
    questionnaire = Questionnaire.query.get_or_404(id)
    form = ExportQuestionnaireForm()
    
    if form.validate_on_submit():
        format = form.format.data
        
        if format == 'json':
            return exporter_json_questionnaire(questionnaire, form)
        # Ajouter les autres formats ici
    
    return render_template('questionnaire/export.html',
                         questionnaire=questionnaire,
                         form=form)

@app.route('/questionnaires/<int:id>/repondre', methods=['POST'])
def questionnaire_repondre_post(id):
    """Traiter la soumission directe du formulaire"""
    try:
        questionnaire = Questionnaire.query.get_or_404(id)
        
        # Récupérer les données du formulaire
        session_id = request.form.get('session_id')
        if not session_id:
            return redirect(url_for('questionnaire_public', code=questionnaire.code))
        
        # Créer une réponse
        reponse = ReponseQuestionnaire(
            questionnaire_id=questionnaire.id,
            session_id=session_id,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string,
            statut='complet'
        )
        
        db.session.add(reponse)
        db.session.commit()
        
        flash('Votre réponse a été enregistrée avec succès!', 'success')
        return redirect(url_for('questionnaire_public', code=questionnaire.code, session_id=session_id))
        
    except Exception as e:
        db.session.rollback()
        flash('Une erreur est survenue lors de l\'enregistrement de votre réponse.', 'error')
        return redirect(url_for('questionnaire_public', code=questionnaire.code))
    

@app.route('/questionnaires/import', methods=['GET', 'POST'])
@login_required
def importer_questionnaire():
    """Importer un questionnaire depuis un fichier"""
    form = ImportQuestionnaireForm()
    
    if form.validate_on_submit():
        import json
        fichier = form.fichier.data
        data = json.load(fichier)
        
        # Créer le questionnaire
        questionnaire = Questionnaire(
            titre=data.get('titre'),
            description=data.get('description'),
            code=data.get('code') or f"import-{datetime.now().strftime('%Y%m%d-%H%M%S')}",
            instructions=data.get('instructions'),
            created_by=current_user.id
        )
        db.session.add(questionnaire)
        db.session.commit()
        
        # Importer les catégories
        if form.importer_categories.data:
            for cat_data in data.get('categories', []):
                categorie = QuestionnaireCategorie(
                    questionnaire_id=questionnaire.id,
                    titre=cat_data.get('titre'),
                    description=cat_data.get('description'),
                    ordre=cat_data.get('ordre', 0)
                )
                db.session.add(categorie)
                db.session.commit()
                
                # Importer les questions
                if form.importer_questions.data:
                    for q_data in cat_data.get('questions', []):
                        question = Question(
                            categorie_id=categorie.id,
                            texte=q_data.get('texte'),
                            description=q_data.get('description'),
                            type=q_data.get('type', 'text'),
                            ordre=q_data.get('ordre', 0),
                            est_obligatoire=q_data.get('est_obligatoire', False)
                        )
                        db.session.add(question)
                        db.session.commit()
                        
                        # Importer les options
                        if form.importer_options.data and q_data.get('options'):
                            for opt_data in q_data.get('options'):
                                option = OptionQuestion(
                                    question_id=question.id,
                                    valeur=opt_data.get('valeur'),
                                    texte=opt_data.get('texte'),
                                    ordre=opt_data.get('ordre', 0)
                                )
                                db.session.add(option)
        
        db.session.commit()
        flash('Questionnaire importé avec succès!', 'success')
        return redirect(url_for('editer_questionnaire', id=questionnaire.id))
    
    return render_template('questionnaire/importer.html', form=form)


# ========================
# FONCTIONS UTILITAIRES
# ========================

def calculer_stats_question(question):
    """Calcule les statistiques pour une question"""
    import statistics
    stats = {
        'question': question.texte,
        'type': question.type,
        'total_reponses': 0,
        'details': {}
    }
    
    # Récupérer toutes les réponses pour cette question
    reponses = ReponseQuestion.query.filter_by(question_id=question.id).all()
    stats['total_reponses'] = len(reponses)
    
    if question.type in ['radio', 'select', 'checkbox']:
        # Compter les choix
        compteur = {}
        for option in question.options:
            compteur[option.texte] = 0
        
        for reponse in reponses:
            if question.type == 'checkbox':
                # Pour les cases à cocher multiples
                for rep_option in reponse.options_selectionnees:
                    compteur[rep_option.option.texte] += 1
            else:
                # Pour les choix uniques
                if reponse.valeur_texte:
                    option = OptionQuestion.query.filter_by(
                        question_id=question.id,
                        valeur=reponse.valeur_texte
                    ).first()
                    if option:
                        compteur[option.texte] += 1
        
        stats['details'] = compteur
    
    elif question.type == 'number':
        # Statistiques numériques
        valeurs = [r.valeur_numerique for r in reponses if r.valeur_numerique is not None]
        if valeurs:
            stats['details'] = {
                'moyenne': sum(valeurs) / len(valeurs),
                'min': min(valeurs),
                'max': max(valeurs),
                'median': statistics.median(valeurs) if len(valeurs) > 1 else valeurs[0]
            }
    
    return stats


def exporter_json_questionnaire(questionnaire, form):
    """Exporter un questionnaire au format JSON"""
    import json
    from flask import make_response
    
    data = {
        'titre': questionnaire.titre,
        'description': questionnaire.description,
        'code': questionnaire.code,
        'instructions': questionnaire.instructions,
        'categories': []
    }
    
    for categorie in questionnaire.categories:
        cat_data = {
            'titre': categorie.titre,
            'description': categorie.description,
            'ordre': categorie.ordre,
            'questions': []
        }
        
        for question in categorie.questions:
            q_data = {
                'texte': question.texte,
                'description': question.description,
                'type': question.type,
                'ordre': question.ordre,
                'est_obligatoire': question.est_obligatoire,
                'options': []
            }
            
            for option in question.options:
                q_data['options'].append({
                    'valeur': option.valeur,
                    'texte': option.texte,
                    'ordre': option.ordre
                })
            
            cat_data['questions'].append(q_data)
        
        data['categories'].append(cat_data)
    
    response = make_response(json.dumps(data, indent=2, ensure_ascii=False))
    response.headers['Content-Type'] = 'application/json'
    response.headers['Content-Disposition'] = f'attachment; filename=questionnaire_{questionnaire.code}.json'
    return response


# ========================
# API ROUTES QUESTIONNAIRE
# ========================

@app.route('/api/question/<int:id>')
@login_required
def api_get_question(id):
    """API: Récupérer une question"""
    try:
        question = Question.query.get_or_404(id)
        return jsonify({
            'success': True,
            'id': question.id,
            'categorie_id': question.categorie_id,
            'texte': question.texte,
            'description': question.description or '',
            'type': question.type,
            'ordre': question.ordre,
            'est_obligatoire': question.est_obligatoire,
            'placeholder': question.placeholder or '',
            'taille_min': question.taille_min,
            'taille_max': question.taille_max,
            'valeurs_min': question.valeurs_min,
            'valeurs_max': question.valeurs_max,
            'pas': question.pas,
            'unite': question.unite or '',
            'echelle_min': question.echelle_min,
            'echelle_max': question.echelle_max,
            'libelle_min': question.libelle_min or '',
            'libelle_max': question.libelle_max or '',
            'options': [{
                'id': option.id,
                'valeur': option.valeur,
                'texte': option.texte,
                'ordre': option.ordre,
                'score': option.score
            } for option in question.options]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/questionnaires/<int:id>/update', methods=['POST'])
@login_required
def update_questionnaire(id):
    """Mettre à jour un questionnaire"""
    questionnaire = Questionnaire.query.get_or_404(id)
    
    questionnaire.titre = request.form.get('titre', questionnaire.titre)
    questionnaire.description = request.form.get('description', questionnaire.description)
    questionnaire.instructions = request.form.get('instructions', questionnaire.instructions)
    questionnaire.code = request.form.get('code', questionnaire.code)
    questionnaire.est_actif = 'est_actif' in request.form
    questionnaire.est_public = 'est_public' in request.form
    
    db.session.commit()
    flash('Questionnaire mis à jour avec succès!', 'success')
    return redirect(url_for('editer_questionnaire', id=questionnaire.id))


@app.route('/api/question/<int:id>/update', methods=['PUT'])
@login_required
def api_update_question(id):
    """API: Mettre à jour une question"""
    try:
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Content-Type must be application/json'}), 400
            
        data = request.get_json()
        question = Question.query.get_or_404(id)
        
        question.texte = data.get('texte', question.texte)
        question.description = data.get('description', question.description)
        question.type = data.get('type', question.type)
        question.ordre = data.get('ordre', question.ordre)
        question.est_obligatoire = data.get('est_obligatoire', question.est_obligatoire)
        
        # Mettre à jour les options si fournies
        if 'options' in data:
            # Supprimer les anciennes options
            OptionQuestion.query.filter_by(question_id=question.id).delete()
            
            # Ajouter les nouvelles options
            for i, opt_data in enumerate(data['options']):
                option = OptionQuestion(
                    question_id=question.id,
                    valeur=opt_data.get('valeur', f'option_{i+1}'),
                    texte=opt_data.get('texte', f'Option {i+1}'),
                    ordre=opt_data.get('ordre', i)
                )
                db.session.add(option)
        
        db.session.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/categorie/<int:id>/question', methods=['POST'])
@login_required
def api_add_question(id):
    """API: Ajouter une question via AJAX"""
    try:
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Content-Type must be application/json'}), 400
            
        data = request.get_json()
        
        if not data.get('texte'):
            return jsonify({'success': False, 'error': 'Le texte de la question est requis'}), 400
        
        question = Question(
            categorie_id=id,
            texte=data.get('texte'),
            description=data.get('description', ''),
            type=data.get('type', 'text'),
            ordre=data.get('ordre', 0),
            est_obligatoire=data.get('est_obligatoire', False)
        )
        
        # Ajouter les options si fournies
        options = data.get('options', [])
        for i, opt_data in enumerate(options):
            option = OptionQuestion(
                question=question,
                valeur=opt_data.get('valeur', f'option_{i+1}'),
                texte=opt_data.get('texte', f'Option {i+1}'),
                ordre=opt_data.get('ordre', i)
            )
            db.session.add(option)
        
        db.session.add(question)
        db.session.commit()
        
        return jsonify({'success': True, 'question_id': question.id})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ========================
# AJOUTER CES ROUTES DANS VOTRE FICHIER ROUTES
# ========================
# ========================
# ROUTES API QUESTIONNAIRE
# ========================
@app.route('/api/questionnaire/<int:id>/reponse', methods=['POST', 'OPTIONS'])
@csrf.exempt  # Ajoutez ce decorator pour désactiver CSRF pour l'API
def api_save_response_route(id):
    """API: Sauvegarder une réponse individuelle - VERSION SIMPLIFIÉE"""
    
    # Gérer les pré-requêtes CORS
    if request.method == 'OPTIONS':
        response = make_response()
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
        response.headers.add('Access-Control-Allow-Methods', 'POST, OPTIONS')
        return response, 200
    
    try:
        # Vérifier le Content-Type
        if not request.is_json:
            return jsonify({
                'success': False, 
                'error': 'Content-Type must be application/json'
            }), 400
        
        data = request.get_json()
        
        # Extraction des champs avec validation
        session_id = data.get('session_id')
        question_id = data.get('question_id')
        valeur = data.get('valeur')
        
        if not session_id:
            return jsonify({'success': False, 'error': 'session_id requis'}), 400
        
        if question_id is None:
            return jsonify({'success': False, 'error': 'question_id requis'}), 400
        
        # Convertir question_id en int
        try:
            question_id = int(question_id)
        except (ValueError, TypeError):
            return jsonify({'success': False, 'error': 'question_id doit être un nombre'}), 400
        
        # Vérifier que le questionnaire existe
        questionnaire = Questionnaire.query.get(id)
        if not questionnaire:
            return jsonify({'success': False, 'error': f'Questionnaire {id} non trouvé'}), 404
        
        # Vérifier que la question existe
        question = Question.query.get(question_id)
        if not question:
            return jsonify({'success': False, 'error': f'Question {question_id} non trouvée'}), 404
        
        # Vérifier que la question appartient au questionnaire
        if question.categorie.questionnaire_id != id:
            return jsonify({'success': False, 'error': f'Question {question_id} n\'appartient pas au questionnaire {id}'}), 400
        
        # Créer ou récupérer la réponse globale
        reponse_questionnaire = ReponseQuestionnaire.query.filter_by(
            questionnaire_id=id,
            session_id=session_id
        ).first()
        
        if not reponse_questionnaire:
            reponse_questionnaire = ReponseQuestionnaire(
                questionnaire_id=id,
                session_id=session_id,
                ip_address=request.remote_addr or '0.0.0.0',
                user_agent=request.user_agent.string[:200] if request.user_agent else '',
                statut='en_cours',
                date_debut=datetime.utcnow()
            )
            db.session.add(reponse_questionnaire)
            db.session.flush()
        
        # Sauvegarder la réponse individuelle
        reponse_question = ReponseQuestion.query.filter_by(
            reponse_questionnaire_id=reponse_questionnaire.id,
            question_id=question_id
        ).first()
        
        if not reponse_question:
            reponse_question = ReponseQuestion(
                reponse_questionnaire_id=reponse_questionnaire.id,
                question_id=question_id
            )
            db.session.add(reponse_question)
        
        # Mettre à jour la valeur selon le type de question
        if question.type in ['text', 'textarea', 'email', 'radio', 'select', 'yesno']:
            reponse_question.valeur_texte = str(valeur) if valeur is not None else None
        elif question.type in ['number', 'rating', 'range']:
            if valeur is not None and str(valeur).strip() != '':
                try:
                    reponse_question.valeur_numerique = float(valeur)
                except (ValueError, TypeError):
                    reponse_question.valeur_numerique = None
            else:
                reponse_question.valeur_numerique = None
        elif question.type == 'date':
            if valeur:
                try:
                    reponse_question.valeur_date = datetime.fromisoformat(valeur.replace('Z', '+00:00')).date()
                except (ValueError, TypeError):
                    reponse_question.valeur_date = None
            else:
                reponse_question.valeur_date = None
        elif question.type == 'checkbox':
            # Gérer les cases à cocher
            ReponseOption.query.filter_by(reponse_question_id=reponse_question.id).delete()
            
            if isinstance(valeur, list):
                for opt_val in valeur:
                    if opt_val:
                        try:
                            option_id = int(opt_val)
                            option = OptionQuestion.query.get(option_id)
                            if option and option.question_id == question_id:
                                reponse_option = ReponseOption(
                                    reponse_question_id=reponse_question.id,
                                    option_id=option_id
                                )
                                db.session.add(reponse_option)
                        except (ValueError, TypeError):
                            continue
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Réponse sauvegardée',
            'question_id': question_id,
            'session_id': session_id,
            'timestamp': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Erreur api_save_response: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False, 
            'error': f'Erreur serveur: {str(e)}'
        }), 500

@app.route('/api/questionnaire/<int:id>/repondre', methods=['POST', 'OPTIONS'])
@csrf.exempt  # Ajoutez ce decorator
def api_submit_questionnaire(id):
    """API: Soumettre un questionnaire complet"""
    
    # Gérer les pré-requêtes CORS
    if request.method == 'OPTIONS':
        response = make_response()
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
        response.headers.add('Access-Control-Allow-Methods', 'POST, OPTIONS')
        return response, 200
    
    try:
        if not request.is_json:
            return jsonify({
                'success': False, 
                'error': 'Content-Type must be application/json'
            }), 400
        
        data = request.get_json()
        
        session_id = data.get('session_id')
        statut = data.get('statut', 'complet')
        nom = data.get('nom', '')
        email = data.get('email', '')
        reponses = data.get('reponses', {})
        
        if not session_id:
            return jsonify({'success': False, 'error': 'session_id requis'}), 400
        
        # Vérifier que le questionnaire existe
        questionnaire = Questionnaire.query.get(id)
        if not questionnaire:
            return jsonify({'success': False, 'error': f'Questionnaire {id} non trouvé'}), 404
        
        # Créer ou récupérer la réponse globale
        reponse_questionnaire = ReponseQuestionnaire.query.filter_by(
            questionnaire_id=id,
            session_id=session_id
        ).first()
        
        if not reponse_questionnaire:
            reponse_questionnaire = ReponseQuestionnaire(
                questionnaire_id=id,
                session_id=session_id,
                ip_address=request.remote_addr or '0.0.0.0',
                user_agent=request.user_agent.string[:200] if request.user_agent else '',
                statut='en_cours',
                date_debut=datetime.utcnow()
            )
            db.session.add(reponse_questionnaire)
            db.session.flush()
        
        # Mettre à jour les informations
        reponse_questionnaire.nom_repondant = nom
        reponse_questionnaire.email_repondant = email
        reponse_questionnaire.statut = statut
        reponse_questionnaire.date_fin = datetime.utcnow()
        
        # Calculer la durée
        if reponse_questionnaire.date_debut:
            duree = (datetime.utcnow() - reponse_questionnaire.date_debut).total_seconds()
            reponse_questionnaire.duree = int(duree)
        
        # Sauvegarder les réponses individuelles
        for question_id_str, reponse_data in reponses.items():
            try:
                question_id = int(question_id_str)
                question = Question.query.get(question_id)
                
                if not question:
                    continue
                
                # Vérifier que la question appartient au questionnaire
                if question.categorie.questionnaire_id != id:
                    continue
                
                # Créer ou mettre à jour la réponse
                reponse_question = ReponseQuestion.query.filter_by(
                    reponse_questionnaire_id=reponse_questionnaire.id,
                    question_id=question_id
                ).first()
                
                if not reponse_question:
                    reponse_question = ReponseQuestion(
                        reponse_questionnaire_id=reponse_questionnaire.id,
                        question_id=question_id
                    )
                    db.session.add(reponse_question)
                
                # Récupérer la valeur
                valeur = reponse_data.get('valeur') if isinstance(reponse_data, dict) else reponse_data
                
                # Mettre à jour la valeur
                if question.type in ['text', 'textarea', 'email', 'radio', 'select', 'yesno']:
                    reponse_question.valeur_texte = str(valeur) if valeur is not None else None
                elif question.type in ['number', 'rating', 'range']:
                    if valeur is not None and str(valeur).strip() != '':
                        try:
                            reponse_question.valeur_numerique = float(valeur)
                        except (ValueError, TypeError):
                            reponse_question.valeur_numerique = None
                    else:
                        reponse_question.valeur_numerique = None
                elif question.type == 'checkbox':
                    # Gérer les cases à cocher
                    ReponseOption.query.filter_by(reponse_question_id=reponse_question.id).delete()
                    
                    if isinstance(valeur, list):
                        for opt_val in valeur:
                            if opt_val:
                                try:
                                    option_id = int(opt_val)
                                    option = OptionQuestion.query.get(option_id)
                                    if option and option.question_id == question_id:
                                        reponse_option = ReponseOption(
                                            reponse_question_id=reponse_question.id,
                                            option_id=option_id
                                        )
                                        db.session.add(reponse_option)
                                except (ValueError, TypeError):
                                    continue
                
            except (ValueError, TypeError) as e:
                print(f"Erreur traitement question {question_id_str}: {e}")
                continue
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Questionnaire soumis avec succès (statut: {statut})',
            'reponse_id': reponse_questionnaire.id
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Erreur soumission questionnaire: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/questionnaire/<int:id>/repondre', methods=['POST'])
def api_soumettre_questionnaire(id):
    """API: Soumettre un questionnaire complet"""
    try:
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Content-Type must be application/json'}), 400
        
        data = request.get_json()
        session_id = data.get('session_id')
        statut = data.get('statut', 'complet')
        nom = data.get('nom', '')
        email = data.get('email', '')
        reponses = data.get('reponses', {})
        
        if not session_id:
            return jsonify({'success': False, 'error': 'session_id requis'}), 400
        
        # Vérifier que le questionnaire existe
        questionnaire = Questionnaire.query.get_or_404(id)
        
        # Créer ou récupérer la réponse
        reponse_questionnaire = ReponseQuestionnaire.query.filter_by(
            questionnaire_id=id,
            session_id=session_id
        ).first()
        
        if not reponse_questionnaire:
            reponse_questionnaire = ReponseQuestionnaire(
                questionnaire_id=id,
                session_id=session_id,
                ip_address=request.remote_addr or '0.0.0.0',
                user_agent=request.user_agent.string[:200] if request.user_agent else '',
                statut='en_cours',
                date_debut=datetime.utcnow()
            )
            db.session.add(reponse_questionnaire)
        
        # Mettre à jour les informations
        reponse_questionnaire.nom_repondant = nom
        reponse_questionnaire.email_repondant = email
        reponse_questionnaire.statut = statut
        reponse_questionnaire.date_fin = datetime.utcnow()
        
        # Calculer la durée
        if reponse_questionnaire.date_debut:
            duree = (datetime.utcnow() - reponse_questionnaire.date_debut).total_seconds()
            reponse_questionnaire.duree = int(duree)
        
        # Sauvegarder les réponses individuelles
        for question_id_str, reponse_data in reponses.items():
            try:
                question_id = int(question_id_str)
                question = Question.query.get(question_id)
                
                if not question:
                    continue
                
                # Vérifier si la question appartient au questionnaire
                if question.categorie.questionnaire_id != id:
                    continue
                
                # Créer ou mettre à jour la réponse
                reponse_question = ReponseQuestion.query.filter_by(
                    reponse_questionnaire_id=reponse_questionnaire.id,
                    question_id=question_id
                ).first()
                
                if not reponse_question:
                    reponse_question = ReponseQuestion(
                        reponse_questionnaire_id=reponse_questionnaire.id,
                        question_id=question_id
                    )
                    db.session.add(reponse_question)
                
                # Mettre à jour la valeur
                valeur = reponse_data.get('valeur')
                question_type = reponse_data.get('type', question.type)
                
                if question_type in ['text', 'textarea', 'email', 'radio', 'select', 'yesno']:
                    reponse_question.valeur_texte = str(valeur) if valeur is not None else None
                    
                elif question_type in ['number', 'rating', 'range']:
                    if valeur is not None and str(valeur).strip() != '':
                        try:
                            reponse_question.valeur_numerique = float(valeur)
                        except (ValueError, TypeError):
                            reponse_question.valeur_numerique = None
                    else:
                        reponse_question.valeur_numerique = None
                        
                elif question_type == 'checkbox':
                    # Supprimer les anciennes options
                    ReponseOption.query.filter_by(reponse_question_id=reponse_question.id).delete()
                    
                    # Ajouter les nouvelles options
                    if isinstance(valeur, list):
                        for opt_val in valeur:
                            if opt_val:
                                option = OptionQuestion.query.filter_by(
                                    question_id=question_id,
                                    valeur=str(opt_val)
                                ).first()
                                
                                if option:
                                    reponse_option = ReponseOption(
                                        reponse_question_id=reponse_question.id,
                                        option_id=option.id
                                    )
                                    db.session.add(reponse_option)
                
            except (ValueError, TypeError) as e:
                print(f"Erreur traitement question {question_id_str}: {e}")
                continue
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Questionnaire soumis avec succès (statut: {statut})',
            'reponse_id': reponse_questionnaire.id
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Erreur soumission questionnaire: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/questionnaire/<int:id>/reponses/<session_id>', methods=['GET'])
def api_get_reponses(id, session_id):
    """Route pour récupérer les réponses d'une session"""
    try:
        print(f"\n{'='*60}")
        print(f"🔍 API GET /api/questionnaire/{id}/reponses/{session_id}")
        
        # Vérifier que le questionnaire existe
        questionnaire = Questionnaire.query.get(id)
        if not questionnaire:
            print(f"❌ Questionnaire {id} non trouvé")
            return jsonify({'error': 'Questionnaire non trouvé'}), 404
        
        # Récupérer la réponse globale
        reponse_questionnaire = ReponseQuestionnaire.query.filter_by(
            questionnaire_id=id,
            session_id=session_id
        ).first()
        
        if not reponse_questionnaire:
            print(f"ℹ️ Aucune réponse trouvée pour session {session_id}")
            return jsonify([]), 200
        
        # Récupérer toutes les réponses individuelles
        reponses_data = []
        for reponse_question in reponse_questionnaire.reponses:
            reponse_data = {
                'question_id': reponse_question.question_id,
                'question_texte': reponse_question.question.texte[:100],
                'question_type': reponse_question.question.type,
                'valeur_texte': reponse_question.valeur_texte,
                'valeur_numerique': reponse_question.valeur_numerique,
                'valeur_date': reponse_question.valeur_date.isoformat() if reponse_question.valeur_date else None
            }
            
            # Pour les questions à choix multiples
            if reponse_question.question.type == 'checkbox':
                options = []
                for reponse_option in reponse_question.options_selectionnees:
                    options.append({
                        'id': reponse_option.option.id,
                        'valeur': reponse_option.option.valeur,
                        'texte': reponse_option.option.texte
                    })
                reponse_data['options'] = options
            
            reponses_data.append(reponse_data)
        
        print(f"✅ {len(reponses_data)} réponses récupérées")
        print(f"{'='*60}\n")
        
        return jsonify(reponses_data), 200
        
    except Exception as e:
        print(f"❌ Erreur récupération réponses: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.after_request
def after_request(response):
    """Ajouter les headers CORS à toutes les réponses"""
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

# ROUTE TEST API
# ========================

@app.route('/api/questionnaire/<int:id>/reponse/test', methods=['POST'])
def test_api_route(id):
    """Route de test pour l'API"""
    print(f"🧪 Test API pour questionnaire {id}")
    print(f"Données: {request.get_json()}")
    
    return jsonify({
        'success': True,
        'message': 'API fonctionne',
        'questionnaire_id': id,
        'timestamp': datetime.utcnow().isoformat()
    }), 200


@app.route('/questionnaires/<string:code>/repondre')
def repondre_questionnaire(code):
    """Page pour répondre à un questionnaire public"""
    questionnaire = Questionnaire.query.filter_by(code=code, est_actif=True).first_or_404()
    
    # Vérifier les dates
    now = datetime.utcnow()
    if questionnaire.date_debut and now < questionnaire.date_debut:
        flash('Ce questionnaire n\'est pas encore disponible.', 'warning')
        return redirect(url_for('index'))
    
    if questionnaire.date_fin and now > questionnaire.date_fin:
        flash('Ce questionnaire n\'est plus disponible.', 'warning')
        return redirect(url_for('index'))
    
    # Générer un ID de session unique
    session_id = request.args.get('session_id')
    if not session_id:
        session_id = str(uuid.uuid4())
    
    # Vérifier si une réponse existe déjà avec cette session
    reponse_existante = ReponseQuestionnaire.query.filter_by(
        questionnaire_id=questionnaire.id,
        session_id=session_id
    ).first()
    
    # Si limité à une réponse par IP
    if questionnaire.limit_une_reponse and not reponse_existante:
        ip_reponse = ReponseQuestionnaire.query.filter_by(
            questionnaire_id=questionnaire.id,
            ip_address=request.remote_addr,
            statut='complet'
        ).first()
        if ip_reponse:
            flash('Vous avez déjà répondu à ce questionnaire.', 'warning')
            return redirect(url_for('index'))
    
    # Préparer les données pour le template
    questionnaire_data = {
        'id': questionnaire.id,
        'titre': questionnaire.titre,
        'description': questionnaire.description,
        'instructions': questionnaire.instructions,
        'code': questionnaire.code,
        'confirmation_message': questionnaire.confirmation_message,
        'redirection_url': questionnaire.redirection_url,
        'afficher_barre_progression': questionnaire.afficher_barre_progression,
        'afficher_numero_questions': questionnaire.afficher_numero_questions,
        'autoriser_sauvegarde_partielle': questionnaire.autoriser_sauvegarde_partielle,
        'collecter_nom': questionnaire.collecter_nom,
        'collecter_email': questionnaire.collecter_email,
        'categories': []
    }
    
    # Préparer les catégories et questions
    for categorie in questionnaire.categories:
        categorie_data = {
            'id': categorie.id,
            'titre': categorie.titre,
            'description': categorie.description,
            'ordre': categorie.ordre,
            'questions': []
        }
        
        for question in categorie.questions:
            question_data = {
                'id': question.id,
                'texte': question.texte,
                'description': question.description,
                'type': question.type,
                'ordre': question.ordre,
                'est_obligatoire': question.est_obligatoire,
                'placeholder': question.placeholder,
                'taille_min': question.taille_min,
                'taille_max': question.taille_max,
                'valeurs_min': question.valeurs_min,
                'valeurs_max': question.valeurs_max,
                'pas': question.pas,
                'unite': question.unite,
                'echelle_min': question.echelle_min,
                'echelle_max': question.echelle_max,
                'libelle_min': question.libelle_min,
                'libelle_max': question.libelle_max,
                'options': [{
                    'id': option.id,
                    'valeur': option.valeur,
                    'texte': option.texte,
                    'ordre': option.ordre,
                    'score': option.score
                } for option in question.options]
            }
            categorie_data['questions'].append(question_data)
        
        questionnaire_data['categories'].append(categorie_data)
    
    return render_template('repondre.html', 
                         questionnaire=questionnaire_data,
                         session_id=session_id)


@app.route('/api/question/<int:id>/delete', methods=['DELETE'])
@login_required
def api_delete_question(id):
    """API: Supprimer une question"""
    try:
        question = Question.query.get_or_404(id)
        db.session.delete(question)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/categorie/<int:id>/update', methods=['PUT'])
@login_required
def api_update_categorie(id):
    """API: Mettre à jour une catégorie"""
    try:
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Content-Type must be application/json'}), 400
            
        data = request.get_json()
        categorie = QuestionnaireCategorie.query.get_or_404(id)
        
        categorie.titre = data.get('titre', categorie.titre)
        categorie.description = data.get('description', categorie.description)
        categorie.ordre = data.get('ordre', categorie.ordre)
        
        db.session.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/categorie/<int:id>/delete', methods=['DELETE'])
@login_required
def api_delete_categorie(id):
    """API: Supprimer une catégorie"""
    try:
        categorie = QuestionnaireCategorie.query.get_or_404(id)
        db.session.delete(categorie)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/questionnaire/<int:id>/reorder-categories', methods=['POST'])
@login_required
def api_reorder_categories(id):
    """API: Réorganiser l'ordre des catégories"""
    try:
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Content-Type must be application/json'}), 400
            
        data = request.get_json()
        order = data.get('order', [])
        
        for i, categorie_id in enumerate(order):
            try:
                categorie_id_int = int(categorie_id)
                categorie = QuestionnaireCategorie.query.get(categorie_id_int)
                if categorie and categorie.questionnaire_id == id:
                    categorie.ordre = i
                    db.session.add(categorie)
            except (ValueError, TypeError):
                continue
        
        db.session.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/categorie/<int:id>/reorder-questions', methods=['POST'])
@login_required
def api_reorder_questions(id):
    """API: Réorganiser l'ordre des questions"""
    try:
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Content-Type must be application/json'}), 400
            
        data = request.get_json()
        order = data.get('order', [])
        
        for i, question_id in enumerate(order):
            try:
                question_id_int = int(question_id)
                question = Question.query.get(question_id_int)
                if question and question.categorie_id == id:
                    question.ordre = i
                    db.session.add(question)
            except (ValueError, TypeError):
                continue
        
        db.session.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ========================
# FONCTIONS API QUESTIONNAIRE
# ========================

def api_save_response(id):
    """API: Sauvegarder une réponse individuelle"""
    try:
        print(f"=== DEBUT api_save_response ===")
        print(f"URL: /api/questionnaire/{id}/reponse")
        print(f"Méthode: {request.method}")
        print(f"Content-Type: {request.content_type}")
        
        if not request.is_json:
            return jsonify({
                'success': False, 
                'error': 'Content-Type must be application/json',
                'received': request.content_type
            }), 400
        
        try:
            data = request.get_json()
            print(f"✅ Données JSON reçues: {data}")
        except Exception as e:
            return jsonify({
                'success': False, 
                'error': f'Invalid JSON: {str(e)}'
            }), 400
            
        session_id = data.get('session_id')
        question_id = data.get('question_id')
        valeur = data.get('valeur')
        
        if not session_id or not question_id:
            return jsonify({
                'success': False, 
                'error': 'session_id et question_id requis'
            }), 400
        
        try:
            question_id = int(question_id)
        except (ValueError, TypeError):
            return jsonify({
                'success': False, 
                'error': f'question_id doit être un nombre, reçu: {question_id}'
            }), 400
        
        # Utiliser db.session.get() au lieu de Model.query.get()
        questionnaire = db.session.get(Questionnaire, id)
        if not questionnaire:
            return jsonify({
                'success': False, 
                'error': f'Questionnaire {id} non trouvé'
            }), 404
        
        question = db.session.get(Question, question_id)
        if not question:
            return jsonify({
                'success': False, 
                'error': f'Question {question_id} non trouvée'
            }), 404
        
        # Créer ou récupérer la réponse globale
        reponse = ReponseQuestionnaire.query.filter_by(
            questionnaire_id=id,
            session_id=session_id
        ).first()
        
        if not reponse:
            reponse = ReponseQuestionnaire(
                questionnaire_id=id,
                session_id=session_id,
                ip_address=request.remote_addr or '0.0.0.0',
                user_agent=request.user_agent.string[:200] if request.user_agent else '',
                statut='en_cours',
                date_debut=datetime.utcnow()
            )
            db.session.add(reponse)
            db.session.flush()
        
        # Sauvegarder la réponse individuelle
        reponse_q = ReponseQuestion.query.filter_by(
            reponse_questionnaire_id=reponse.id,
            question_id=question_id
        ).first()
        
        if not reponse_q:
            reponse_q = ReponseQuestion(
                reponse_questionnaire_id=reponse.id,
                question_id=question_id
            )
            db.session.add(reponse_q)
        
        # Mettre à jour la valeur selon le type
        if question.type in ['text', 'textarea', 'email', 'radio', 'select', 'yesno']:
            reponse_q.valeur_texte = str(valeur) if valeur is not None else None
            
        elif question.type in ['number', 'rating', 'range']:
            if valeur is not None and str(valeur).strip() != '':
                try:
                    reponse_q.valeur_numerique = float(valeur)
                except (ValueError, TypeError):
                    reponse_q.valeur_numerique = None
            else:
                reponse_q.valeur_numerique = None
                
        elif question.type == 'date':
            if valeur:
                try:
                    date_str = str(valeur).strip()
                    try:
                        valeur_date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    except ValueError:
                        try:
                            valeur_date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M:%S')
                        except ValueError:
                            valeur_date = datetime.strptime(date_str, '%Y-%m-%d')
                    reponse_q.valeur_date = valeur_date
                except Exception:
                    reponse_q.valeur_date = None
            else:
                reponse_q.valeur_date = None
                
        elif question.type == 'checkbox':
            # Supprimer les anciennes options
            ReponseOption.query.filter_by(reponse_question_id=reponse_q.id).delete()
            
            # Ajouter les nouvelles options
            if isinstance(valeur, list):
                for opt_val in valeur:
                    if opt_val:
                        try:
                            option = None
                            if isinstance(opt_val, int) or (isinstance(opt_val, str) and opt_val.isdigit()):
                                option = db.session.get(OptionQuestion, int(opt_val))
                            else:
                                option = OptionQuestion.query.filter_by(
                                    question_id=question_id,
                                    valeur=str(opt_val)
                                ).first()
                            
                            if option:
                                reponse_option = ReponseOption(
                                    reponse_question_id=reponse_q.id,
                                    option_id=option.id
                                )
                                db.session.add(reponse_option)
                        except (ValueError, TypeError):
                            continue
            elif valeur:
                try:
                    option = None
                    if isinstance(valeur, int) or (isinstance(valeur, str) and valeur.isdigit()):
                        option = db.session.get(OptionQuestion, int(valeur))
                    else:
                        option = OptionQuestion.query.filter_by(
                            question_id=question_id,
                            valeur=str(valeur)
                        ).first()
                    
                    if option:
                        reponse_option = ReponseOption(
                            reponse_question_id=reponse_q.id,
                            option_id=option.id
                        )
                        db.session.add(reponse_option)
                except (ValueError, TypeError):
                    pass
        
        db.session.commit()
        
        result = {
            'success': True,
            'message': 'Réponse sauvegardée',
            'data': {
                'questionnaire_id': id,
                'session_id': session_id,
                'question_id': question_id
            }
        }
        
        print(f"✅ Réponse API: {result}")
        return jsonify(result), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Erreur api_save_response: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return jsonify({
            'success': False, 
            'error': str(e)
        }), 500
    finally:
        print(f"=== FIN api_save_response ===\n")



@app.route('/api/reponse/<int:id>/delete', methods=['DELETE'])
@login_required
def api_delete_reponse(id):
    """API: Supprimer une réponse complète"""
    try:
        reponse = ReponseQuestionnaire.query.get_or_404(id)
        db.session.delete(reponse)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/audit/<int:audit_id>/statistiques')
@login_required
def api_statistiques_audit(audit_id):
    """API pour les statistiques d'audit"""
    audit = Audit.query.get_or_404(audit_id)
    rapport = generer_rapport_audit_complet(audit_id)
    
    return jsonify(rapport['statistiques'])

@app.route('/api/risques/processus/<int:processus_id>')
@login_required
def api_risques_par_processus(processus_id):
    processus = Processus.query.get_or_404(processus_id)
    risques = Risque.query.filter(Risque.processus_concerne.ilike(f"%{processus.nom}%")).all()
    return jsonify([{'id': r.id, 'reference': r.reference, 'intitule': r.intitule} for r in risques])

# Ajoutez cette fonction après toutes vos routes
@app.after_request
def after_request(response):
    """Ajouter les headers CORS à toutes les réponses"""
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response


# Route pour la page d'accueil publique
@app.route('/accueil')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')



if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5005)
