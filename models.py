from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


# -------------------- USER --------------------
class User(UserMixin, db.Model):
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), default='utilisateur')
    department = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Permissions spécifiques (JSON pour flexibilité)
    permissions = db.Column(db.JSON, default={
        'can_view_dashboard': True,
        'can_manage_risks': False,
        'can_manage_kri': False,
        'can_manage_audit': False,
        'can_manage_regulatory': False,
        'can_manage_logigram': False,
        'can_manage_users': False,
        'can_manage_settings': False,
        'can_export_data': False,
        'can_view_reports': True,
        'can_delete_data': False,
        'can_manage_permissions': False,
        'can_access_all_departments': False,
        'can_archive_data': False,
        'can_validate_risks': False,
        'can_confirm_evaluations': False
    })

    # Relations
    directions_managees = db.relationship('Direction', back_populates='responsable', lazy=True)
    services_managees = db.relationship('Service', back_populates='responsable', lazy=True)
    processus_geres = db.relationship('Processus', back_populates='responsable', lazy=True)
    
    # Relations avec EvaluationRisque
    evaluations_faites = db.relationship('EvaluationRisque', back_populates='evaluateur_final',
                                        foreign_keys='EvaluationRisque.evaluateur_final_id', lazy=True)
    
    validations_faites = db.relationship('EvaluationRisque', back_populates='validateur',
                                        foreign_keys='EvaluationRisque.validateur_id', lazy=True)
    
    pre_evaluations_faites = db.relationship('EvaluationRisque', back_populates='referent_pre_evaluation',
                                            foreign_keys='EvaluationRisque.referent_pre_evaluation_id', lazy=True)
    
    # Relations avec Cartographie
    cartographies_crees = db.relationship('Cartographie', back_populates='createur',
                                         foreign_keys='Cartographie.created_by', lazy=True)
    
    # Relations avec Risque
    risques_crees = db.relationship('Risque', back_populates='createur',
                                   foreign_keys='Risque.created_by', lazy=True)
    risques_archives = db.relationship('Risque', back_populates='archive_user',
                                       foreign_keys='Risque.archived_by', lazy=True)
    
    # Relations avec KRI
    kris_geres = db.relationship('KRI', back_populates='responsable_mesure', 
                                foreign_keys='KRI.responsable_mesure_id', lazy=True)
    
    kris_crees = db.relationship('KRI', back_populates='createur',
                                foreign_keys='KRI.created_by', lazy=True)
    
    kris_archives = db.relationship('KRI', back_populates='archive_par',
                                   foreign_keys='KRI.archived_by', lazy=True)
    
    # Relations avec Audit
    audits_realises = db.relationship('Audit', back_populates='responsable',
                                     foreign_keys='Audit.responsable_id', lazy=True)
    
    audits_crees = db.relationship('Audit', back_populates='createur',
                                  foreign_keys='Audit.created_by', lazy=True)
    
    # Relations avec autres modèles
    mesures_prises = db.relationship('MesureKRI', back_populates='createur', lazy=True)
    veilles_crees = db.relationship('VeilleReglementaire', back_populates='createur', lazy=True)
    actions_conformite = db.relationship('ActionConformite', back_populates='responsable', lazy=True)
    documents_veille = db.relationship('VeilleDocument', back_populates='uploader', 
                                      foreign_keys='VeilleDocument.uploaded_by', lazy=True)
    
    # Relations avec Logigramme
    logigrammes_crees = db.relationship('ProcessusActivite', back_populates='createur',
                                       foreign_keys='ProcessusActivite.created_by', lazy=True)
    
    # Journal d'activité
    activites = db.relationship('JournalActivite', back_populates='utilisateur',
                               foreign_keys='JournalActivite.utilisateur_id', lazy=True)
    
    # Plans d'action
    plans_action = db.relationship('PlanAction', back_populates='responsable',
                                  foreign_keys='PlanAction.responsable_id', lazy=True)

    # Méthodes pour les permissions
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_permission(self, permission):
        """Vérifie si l'utilisateur a une permission spécifique"""
        if self.role == 'admin':
            return True
        return self.permissions.get(permission, False)
    
    def get_allowed_sections(self):
        """Retourne les sections accessibles par l'utilisateur"""
        sections = []
        
        if self.has_permission('can_view_dashboard'):
            sections.append('dashboard')
        
        if self.has_permission('can_manage_risks'):
            sections.extend(['cartographie', 'risques', 'matrices'])
        
        if self.has_permission('can_manage_kri'):
            sections.append('kri')
        
        if self.has_permission('can_manage_audit'):
            sections.extend(['audit', 'plans_action', 'constatations'])
        
        if self.has_permission('can_manage_regulatory'):
            sections.append('veille')
        
        if self.has_permission('can_manage_logigram'):
            sections.append('logigrammes')
        
        if self.has_permission('can_manage_users'):
            sections.append('administration')
        
        if self.has_permission('can_view_reports'):
            sections.append('rapports')
        
        return sections
    
    def get_role_display_name(self):
        """Retourne le nom d'affichage du rôle"""
        role_names = {
            'admin': 'Administrateur',
            'manager': 'Manager',
            'auditeur': 'Auditeur',
            'compliance': 'Responsable Conformité',
            'consultant': 'Consultant',
            'utilisateur': 'Utilisateur'
        }
        return role_names.get(self.role, self.role.title())
    
    def update_last_login(self):
        """Met à jour la date de dernière connexion"""
        self.last_login = datetime.utcnow()
        db.session.commit()
    
    def can_access_department(self, department_id):
        """Vérifie si l'utilisateur peut accéder à un département spécifique"""
        if self.has_permission('can_access_all_departments'):
            return True
        
        # Vérifier si l'utilisateur est responsable de ce département
        from models import Direction, Service
        if department_id:
            # Vérifier dans les directions
            direction = Direction.query.get(department_id)
            if direction and direction.responsable_id == self.id:
                return True
            
            # Vérifier dans les services
            service = Service.query.get(department_id)
            if service and service.responsable_id == self.id:
                return True
        
        return False
    
    # NOUVELLES MÉTHODES POUR LES AUDITS - CORRECTION DE L'INDENTATION
    def can_edit_audit(self, audit):
        """Vérifie si l'utilisateur peut modifier un audit"""
        return (self.role in ['admin', 'referent'] or 
                self.id == audit.responsable_id or 
                self.id == audit.created_by)
    
    def can_archive_audit(self, audit):
        """Vérifie si l'utilisateur peut archiver un audit"""
        return self.role in ['admin', 'referent'] or self.id == audit.responsable_id
    
    def can_delete_audit(self, audit):
        """Vérifie si l'utilisateur peut supprimer un audit"""
        return self.role == 'admin'
    
    def can_restore_audit(self, audit):
        """Vérifie si l'utilisateur peut restaurer un audit"""
        return self.role in ['admin', 'referent']
    
    def can_add_constatation(self, audit):
        """Vérifie si l'utilisateur peut ajouter une constatation"""
        return (self.role in ['admin', 'referent', 'auditeur'] or 
                self.id == audit.responsable_id or 
                str(self.id) in (audit.equipe_audit_ids or '').split(','))
    
    def can_edit_plan(self, plan):
        """Vérifie si l'utilisateur peut modifier un plan d'action"""
        return (self.role in ['admin', 'referent'] or 
                self.id == plan.responsable_id or 
                self.id == plan.audit.responsable_id)
    
    def get_assigned_departments(self):
        """Retourne les départements assignés à l'utilisateur"""
        from models import Direction, Service
        
        departments = []
        
        # Directions managées
        for direction in self.directions_managees:
            departments.append({
                'id': direction.id,
                'name': direction.nom,
                'type': 'direction'
            })
        
        # Services managés
        for service in self.services_managees:
            departments.append({
                'id': service.id,
                'name': service.nom,
                'type': 'service'
            })
        
        return departments
    
    def __repr__(self):
        return f'<User {self.username} ({self.role})>'

# -------------------- DIRECTION --------------------
class Direction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    responsable = db.relationship('User', back_populates='directions_managees')
    services = db.relationship('Service', back_populates='direction', lazy=True)
    cartographies = db.relationship('Cartographie', back_populates='direction', lazy=True)
    processus = db.relationship('Processus', back_populates='direction', lazy=True)

# -------------------- SERVICE --------------------
class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    direction_id = db.Column(db.Integer, db.ForeignKey('direction.id'))
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    direction = db.relationship('Direction', back_populates='services')
    responsable = db.relationship('User', back_populates='services_managees')
    processus = db.relationship('Processus', back_populates='service', lazy=True)
    cartographies = db.relationship('Cartographie', back_populates='service', lazy=True)

# -------------------- CARTOGRAPHIE --------------------
# Dans models.py, dans la classe Cartographie, ajoutez :

class Cartographie(db.Model):
    __tablename__ = 'cartographie'
    
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    direction_id = db.Column(db.Integer, db.ForeignKey('direction.id'))
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'))
    type_cartographie = db.Column(db.String(50), default='direction')
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relations
    direction = db.relationship('Direction', back_populates='cartographies')
    service = db.relationship('Service', back_populates='cartographies')
    createur = db.relationship('User', foreign_keys=[created_by])
    risques = db.relationship('Risque', back_populates='cartographie')
    campagnes = db.relationship('CampagneEvaluation', back_populates='cartographie', cascade='all, delete-orphan')  # AJOUTÉ

# -------------------- RISQUE --------------------
class Risque(db.Model):
    __tablename__ = 'risques'
    id = db.Column(db.Integer, primary_key=True)
    cartographie_id = db.Column(db.Integer, db.ForeignKey('cartographie.id'))
    reference = db.Column(db.String(50), unique=True, nullable=False)
    intitule = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text)
    processus_concerne = db.Column(db.String(200))
    categorie = db.Column(db.String(100))
    type_risque = db.Column(db.String(100))
    cause_racine = db.Column(db.Text)
    consequences = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_archived = db.Column(db.Boolean, default=False)
    archived_at = db.Column(db.DateTime)
    archived_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    archive_reason = db.Column(db.Text)

    cartographie = db.relationship('Cartographie', back_populates='risques')
    createur = db.relationship('User', foreign_keys=[created_by], back_populates='risques_crees')
    archive_user = db.relationship('User', foreign_keys=[archived_by], back_populates='risques_archives')
    evaluations = db.relationship('EvaluationRisque', back_populates='risque', lazy=True)
    
    # CORRECTION: Relation KRI avec primaryjoin explicite
    kri = db.relationship('KRI', back_populates='risque', uselist=False, lazy=True,
                         primaryjoin='Risque.id == KRI.risque_id')

# -------------------- EVALUATION RISQUE (CORRIGÉ) --------------------
# -------------------- EVALUATION RISQUE (CORRIGÉ) --------------------
class EvaluationRisque(db.Model):
    __tablename__ = 'evaluations_risque'
    
    id = db.Column(db.Integer, primary_key=True)
    risque_id = db.Column(db.Integer, db.ForeignKey('risques.id'), nullable=False)
    campagne_id = db.Column(db.Integer, db.ForeignKey('campagnes_evaluation.id'), nullable=True)

    # Phase 1 - Pré-évaluation
    referent_pre_evaluation_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    date_pre_evaluation = db.Column(db.DateTime)
    impact_pre = db.Column(db.Integer)
    probabilite_pre = db.Column(db.Integer)
    niveau_maitrise_pre = db.Column(db.Integer)
    commentaire_pre_evaluation = db.Column(db.Text)
    
    # Phase 2 - Validation  
    validateur_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    date_validation = db.Column(db.DateTime)
    statut_validation = db.Column(db.String(20), default='en_attente')
    impact_val = db.Column(db.Integer)
    probabilite_val = db.Column(db.Integer)
    niveau_maitrise_val = db.Column(db.Integer)
    commentaire_validation = db.Column(db.Text)
    
    # Phase 3 - Confirmation
    evaluateur_final_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    date_confirmation = db.Column(db.DateTime)
    impact_conf = db.Column(db.Integer)
    probabilite_conf = db.Column(db.Integer)
    niveau_maitrise_conf = db.Column(db.Integer)
    commentaire_confirmation = db.Column(db.Text)
    
    # Informations de campagne (pour compatibilité ascendante)
    campagne_nom = db.Column(db.String(200))
    campagne_date_debut = db.Column(db.Date)
    campagne_date_fin = db.Column(db.Date)
    campagne_objectif = db.Column(db.Text)
    
    # Résultats finaux
    score_risque = db.Column(db.Integer)
    niveau_risque = db.Column(db.String(20))
    type_evaluation = db.Column(db.String(50), default='pre_evaluation')
    
    # Audit
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relations
    risque = db.relationship('Risque', back_populates='evaluations')
    campagne = db.relationship('CampagneEvaluation', back_populates='evaluations')
    referent_pre_evaluation = db.relationship('User', foreign_keys=[referent_pre_evaluation_id])
    validateur = db.relationship('User', foreign_keys=[validateur_id])
    evaluateur_final = db.relationship('User', foreign_keys=[evaluateur_final_id])
    createur = db.relationship('User', foreign_keys=[created_by])

    def get_valeurs_finales(self):
        """Retourne les valeurs finales selon la hiérarchie triphasée"""
        return {
            'impact': self.impact_conf or self.impact_val or self.impact_pre,
            'probabilite': self.probabilite_conf or self.probabilite_val or self.probabilite_pre,
            'niveau_maitrise': self.niveau_maitrise_conf or self.niveau_maitrise_val or self.niveau_maitrise_pre,
            'score': self.score_risque,
            'niveau_risque': self.niveau_risque,
            'phase': 'confirmee' if self.date_confirmation else 
                    'validee' if self.date_validation else 
                    'pre_evaluation'
        }
    
    def est_complete(self):
        """Vérifie si l'évaluation est complète (toutes les phases)"""
        return bool(self.date_confirmation)

    def __repr__(self):
        return f'<EvaluationRisque {self.id} pour risque {self.risque_id}>'

class CampagneEvaluation(db.Model):
    __tablename__ = 'campagnes_evaluation'
    
    id = db.Column(db.Integer, primary_key=True)
    cartographie_id = db.Column(db.Integer, db.ForeignKey('cartographie.id'), nullable=False)
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    date_debut = db.Column(db.Date)
    date_fin = db.Column(db.Date)
    statut = db.Column(db.String(20), default='en_cours')  # en_cours, terminee, archivee
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relations
    cartographie = db.relationship('Cartographie', back_populates='campagnes')
    createur = db.relationship('User', foreign_keys=[created_by])
    evaluations = db.relationship('EvaluationRisque', back_populates='campagne', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<CampagneEvaluation {self.id}: {self.nom}>'

# -------------------- KRI (CORRIGÉ) --------------------
class KRI(db.Model):
    __tablename__ = 'kri'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # TYPE D'INDICATEUR : 'kri' ou 'kpi'
    type_indicateur = db.Column(db.String(50), nullable=True)  # Ajoutez cette ligne si manquante
    
    # RISQUE ASSOCIÉ (optionnel, surtout pour les KPI)
    risque_id = db.Column(db.Integer, db.ForeignKey('risques.id'), nullable=True)
    
    # INFORMATIONS DE BASE
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    formule_calcul = db.Column(db.String(300))
    unite_mesure = db.Column(db.String(50))
    
    # SEUILS D'ALERTE
    seuil_alerte = db.Column(db.Float)
    seuil_critique = db.Column(db.Float)
    
    # SENS D'ÉVALUATION DES SEUILS
    sens_evaluation_seuil = db.Column(db.String(20), default='superieur')
    # 'superieur' : Risque si valeur actuelle > seuil (défaut)
    # 'inferieur' : Risque si valeur actuelle < seuil
    
    # FRÉQUENCE ET RESPONSABLE
    frequence_mesure = db.Column(db.String(50))
    responsable_mesure_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    # MÉTADONNÉES SUPPLÉMENTAIRES
    categorie = db.Column(db.String(50))
    source_donnees = db.Column(db.String(100))
    notes_internes = db.Column(db.Text)
    
    # TIMESTAMPS ET ÉTAT
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    est_actif = db.Column(db.Boolean, default=True)
    archived_at = db.Column(db.DateTime)
    archived_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))

    # RELATIONS
    risque = db.relationship('Risque', back_populates='kri')
    responsable_mesure = db.relationship('User', foreign_keys=[responsable_mesure_id], back_populates='kris_geres')
    createur = db.relationship('User', foreign_keys=[created_by], back_populates='kris_crees')
    archive_par = db.relationship('User', foreign_keys=[archived_by])
    mesures = db.relationship('MesureKRI', back_populates='kri', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<{self.get_type_display()} {self.nom}>'

    def to_dict(self):
        return {
            'id': self.id,
            'type_indicateur': self.type_indicateur,
            'risque_id': self.risque_id,
            'nom': self.nom,
            'description': self.description,
            'formule_calcul': self.formule_calcul,
            'unite_mesure': self.unite_mesure,
            'seuil_alerte': self.seuil_alerte,
            'seuil_critique': self.seuil_critique,
            'sens_evaluation_seuil': self.sens_evaluation_seuil,
            'frequence_mesure': self.frequence_mesure,
            'responsable_mesure_id': self.responsable_mesure_id,
            'categorie': self.categorie,
            'source_donnees': self.source_donnees,
            'notes_internes': self.notes_internes,
            'est_actif': self.est_actif,
            'archived_at': self.archived_at.isoformat() if self.archived_at else None,
            'archived_by': self.archived_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'created_by': self.created_by
        }

    def archiver(self, user_id):
        """Archiver l'indicateur"""
        self.est_actif = False
        self.archived_at = datetime.utcnow()
        self.archived_by = user_id
        self.updated_at = datetime.utcnow()

    def restaurer(self):
        """Restaurer l'indicateur"""
        self.est_actif = True
        self.archived_at = None
        self.archived_by = None
        self.updated_at = datetime.utcnow()

    def get_derniere_mesure(self):
        """Obtenir la dernière mesure"""
        if self.mesures:
            return max(self.mesures, key=lambda x: x.date_mesure)
        return None

    def get_statistiques(self):
        """Obtenir les statistiques de l'indicateur"""
        if not self.mesures:
            return None
            
        valeurs = [m.valeur for m in self.mesures]
        return {
            'moyenne': sum(valeurs) / len(valeurs) if valeurs else 0,
            'min': min(valeurs) if valeurs else 0,
            'max': max(valeurs) if valeurs else 0,
            'nb_mesures': len(valeurs),
            'derniere_valeur': valeurs[-1] if valeurs else None
        }

    def get_etat_alerte(self, valeur):
        """Retourne l'état d'alerte basé sur le sens d'évaluation"""
        if valeur is None:
            return 'inconnu'
        
        # Pour les KPI, on utilise aussi la logique des seuils mais avec des libellés différents
        if self.sens_evaluation_seuil == 'inferieur':
            # Risque/alerte si valeur < seuil
            if self.seuil_critique is not None and valeur <= self.seuil_critique:
                return 'critique' if self.type_indicateur == 'kri' else 'hors_cible'
            elif self.seuil_alerte is not None and valeur <= self.seuil_alerte:
                return 'alerte' if self.type_indicateur == 'kri' else 'sous_performance'
            else:
                return 'normal' if self.type_indicateur == 'kri' else 'dans_cible'
        else:
            # Risque/alerte si valeur > seuil (par défaut)
            if self.seuil_critique is not None and valeur >= self.seuil_critique:
                return 'critique' if self.type_indicateur == 'kri' else 'hors_cible'
            elif self.seuil_alerte is not None and valeur >= self.seuil_alerte:
                return 'alerte' if self.type_indicateur == 'kri' else 'sous_performance'
            else:
                return 'normal' if self.type_indicateur == 'kri' else 'dans_cible'
    
    def get_couleur_etat(self, valeur):
        """Retourne la couleur Bootstrap correspondant à l'état"""
        etat = self.get_etat_alerte(valeur)
        
        if self.type_indicateur == 'kri':
            couleurs = {
                'critique': 'danger',
                'alerte': 'warning',
                'normal': 'success',
                'inconnu': 'secondary'
            }
        else:  # KPI
            couleurs = {
                'hors_cible': 'danger',
                'sous_performance': 'warning',
                'dans_cible': 'success',
                'inconnu': 'secondary'
            }
        
        return couleurs.get(etat, 'secondary')
    
    def get_libelle_etat(self, valeur):
        """Retourne le libellé de l'état selon le type d'indicateur"""
        etat = self.get_etat_alerte(valeur)
        
        if self.type_indicateur == 'kri':
            libelles = {
                'critique': 'CRITIQUE',
                'alerte': 'ALERTE',
                'normal': 'NORMAL',
                'inconnu': 'N/A'
            }
        else:  # KPI
            libelles = {
                'hors_cible': 'HORS CIBLE',
                'sous_performance': 'SOUS-PERFORMANCE',
                'dans_cible': 'DANS CIBLE',
                'inconnu': 'N/A'
            }
        
        return libelles.get(etat, 'INCONNU')
    
    def get_description_sens_evaluation(self):
        """Retourne une description lisible du sens d'évaluation"""
        if self.type_indicateur == 'kri':
            descriptions = {
                'superieur': 'Risque si valeur > seuil',
                'inferieur': 'Risque si valeur < seuil'
            }
        else:  # KPI
            descriptions = {
                'superieur': 'Sous-performance si valeur > seuil',
                'inferieur': 'Sous-performance si valeur < seuil'
            }
        
        return descriptions.get(self.sens_evaluation_seuil, 'Sens non défini')
    
    def get_type_display(self):
        """Retourne l'affichage du type d'indicateur"""
        types = {
            'kri': 'KRI',
            'kpi': 'KPI'
        }
        return types.get(self.type_indicateur, 'Indicateur')
    
    def get_couleur_type(self):
        """Retourne la couleur Bootstrap selon le type"""
        return 'danger' if self.type_indicateur == 'kri' else 'success'
    
    def get_icon_type(self):
        """Retourne l'icône FontAwesome selon le type"""
        return 'exclamation-triangle' if self.type_indicateur == 'kri' else 'chart-line'
    
    def est_associe_risque(self):
        """Vérifie si l'indicateur est associé à un risque"""
        return self.risque_id is not None
    
    def get_risque_associe_info(self):
        """Retourne les informations du risque associé si disponible"""
        if self.risque:
            return {
                'reference': self.risque.reference,
                'intitule': self.risque.intitule,
                'niveau': self.risque.get_derniere_evaluation_niveau() if self.risque.evaluations else 'N/A'
            }
        return None
    
    def peut_etre_supprime(self):
        """Vérifie si l'indicateur peut être supprimé"""
        # Un indicateur sans mesure peut être supprimé
        return len(self.mesures) == 0
    
    def clone(self, nouveau_nom=None, nouveau_createur_id=None):
        """Clone l'indicateur avec un nouveau nom"""
        clone = KRI(
            type_indicateur=self.type_indicateur,
            risque_id=self.risque_id,
            nom=nouveau_nom or f"{self.nom} (Copie)",
            description=self.description,
            formule_calcul=self.formule_calcul,
            unite_mesure=self.unite_mesure,
            seuil_alerte=self.seuil_alerte,
            seuil_critique=self.seuil_critique,
            sens_evaluation_seuil=self.sens_evaluation_seuil,
            frequence_mesure=self.frequence_mesure,
            responsable_mesure_id=self.responsable_mesure_id,
            categorie=self.categorie,
            source_donnees=self.source_donnees,
            notes_internes=self.notes_internes,
            created_by=nouveau_createur_id or self.created_by
        )
        return clone

    @classmethod
    def get_actifs(cls):
        """Obtenir tous les indicateurs actifs"""
        return cls.query.filter_by(est_actif=True).order_by(cls.type_indicateur, cls.nom).all()
    
    @classmethod
    def get_actifs_par_type(cls, type_indicateur):
        """Obtenir tous les indicateurs actifs d'un type spécifique"""
        return cls.query.filter_by(est_actif=True, type_indicateur=type_indicateur).order_by(cls.nom).all()
    
    @classmethod
    def get_kris_actifs(cls):
        """Obtenir tous les KRI actifs"""
        return cls.get_actifs_par_type('kri')
    
    @classmethod
    def get_kpis_actifs(cls):
        """Obtenir tous les KPI actifs"""
        return cls.get_actifs_par_type('kpi')

    @classmethod
    def get_archives(cls):
        """Obtenir tous les indicateurs archivés"""
        return cls.query.filter_by(est_actif=False).order_by(cls.archived_at.desc()).all()

    @classmethod
    def get_par_risque(cls, risque_id):
        """Obtenir les indicateurs d'un risque spécifique"""
        return cls.query.filter_by(risque_id=risque_id, est_actif=True).all()
    
    @classmethod
    def get_sans_risque(cls):
        """Obtenir les indicateurs non associés à un risque"""
        return cls.query.filter(cls.risque_id.is_(None), cls.est_actif==True).all()
    
    @classmethod
    def get_statistiques_globales(cls):
        """Obtenir les statistiques globales des indicateurs"""
        total = cls.query.filter_by(est_actif=True).count()
        kris = cls.query.filter_by(est_actif=True, type_indicateur='kri').count()
        kpis = cls.query.filter_by(est_actif=True, type_indicateur='kpi').count()
        avec_risque = cls.query.filter(cls.risque_id.isnot(None), cls.est_actif==True).count()
        sans_risque = total - avec_risque
        
        return {
            'total': total,
            'kris': kris,
            'kpis': kpis,
            'avec_risque': avec_risque,
            'sans_risque': sans_risque,
            'pourcentage_kris': (kris / total * 100) if total > 0 else 0,
            'pourcentage_kpis': (kpis / total * 100) if total > 0 else 0
        }

# -------------------- MESURE KRI --------------------
class MesureKRI(db.Model):
    __tablename__ = 'mesure_kri'
    
    id = db.Column(db.Integer, primary_key=True)
    kri_id = db.Column(db.Integer, db.ForeignKey('kri.id'))
    valeur = db.Column(db.Float, nullable=False)
    date_mesure = db.Column(db.DateTime, nullable=False)
    commentaire = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    kri = db.relationship('KRI', back_populates='mesures')
    createur = db.relationship('User', back_populates='mesures_prises', foreign_keys=[created_by])

# -------------------- SOUS-ETAPE PROCESSUS --------------------
class SousEtapeProcessus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    etape_id = db.Column(db.Integer, db.ForeignKey('etape_processus.id'))
    ordre = db.Column(db.Integer, nullable=False)
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    duree_estimee = db.Column(db.String(50))
    inputs = db.Column(db.Text)
    outputs = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    etape = db.relationship('EtapeProcessus', back_populates='sous_etapes')
    responsable = db.relationship('User', backref='sous_etapes_gerees')

# -------------------- LIEN PROCESSUS --------------------
class LienProcessus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'))
    etape_source_id = db.Column(db.Integer, db.ForeignKey('etape_processus.id'))
    etape_cible_id = db.Column(db.Integer, db.ForeignKey('etape_processus.id'))
    type_lien = db.Column(db.String(50), default='sequence')
    label = db.Column(db.String(100))
    position_x = db.Column(db.Float)
    position_y = db.Column(db.Float)
    direction = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    processus = db.relationship('Processus', back_populates='liens')
    etape_source = db.relationship('EtapeProcessus', foreign_keys=[etape_source_id], backref='liens_sortants')
    etape_cible = db.relationship('EtapeProcessus', foreign_keys=[etape_cible_id], backref='liens_entrants')

# -------------------- ZONE RISQUE PROCESSUS --------------------
class ZoneRisqueProcessus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'))
    etape_source_id = db.Column(db.Integer, db.ForeignKey('etape_processus.id'))
    etape_cible_id = db.Column(db.Integer, db.ForeignKey('etape_processus.id'))
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    type_risque = db.Column(db.String(100))
    niveau_risque = db.Column(db.String(20))
    impact = db.Column(db.Text)
    mesures_controle = db.Column(db.Text)
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    processus = db.relationship('Processus', back_populates='zones_risque')
    etape_source = db.relationship('EtapeProcessus', foreign_keys=[etape_source_id], backref='zones_risque_source')
    etape_cible = db.relationship('EtapeProcessus', foreign_keys=[etape_cible_id], backref='zones_risque_cible')
    responsable = db.relationship('User', backref='zones_risque_geres')

# -------------------- CONTROLE PROCESSUS --------------------
class ControleProcessus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'))
    etape_id = db.Column(db.Integer, db.ForeignKey('etape_processus.id'))
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    type_controle = db.Column(db.String(100))
    frequence = db.Column(db.String(50))
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    statut = db.Column(db.String(20), default='actif')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    processus = db.relationship('Processus', back_populates='controles')
    etape = db.relationship('EtapeProcessus', back_populates='controles')
    responsable = db.relationship('User', backref='controles_geres')

# -------------------- ETAPE PROCESSUS --------------------
class EtapeProcessus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'))
    ordre = db.Column(db.Integer, nullable=False)
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    duree_estimee = db.Column(db.String(50))
    inputs = db.Column(db.Text)
    outputs = db.Column(db.Text)
    
    # CHAMPS POUR L'ORGANIGRAMME FLUIDE
    type_etape = db.Column(db.String(20), default='action')
    position_x = db.Column(db.Integer, default=0)
    position_y = db.Column(db.Integer, default=0)
    couleur = db.Column(db.String(20), default='#007bff')
    largeur = db.Column(db.Integer, default=120)
    hauteur = db.Column(db.Integer, default=60)
    
    # TIMESTAMPS POUR SYNCHRO
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    processus = db.relationship('Processus', back_populates='etapes')
    responsable = db.relationship('User', backref='etapes_gerees')
    sous_etapes = db.relationship('SousEtapeProcessus', back_populates='etape', lazy=True)
    controles = db.relationship('ControleProcessus', back_populates='etape', lazy=True)

# -------------------- PROCESSUS --------------------
class Processus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    direction_id = db.Column(db.Integer, db.ForeignKey('direction.id'))
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'))
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    version = db.Column(db.String(20))
    statut = db.Column(db.String(20), default='actif')
    
    # NOUVEAUX CHAMPS POUR SYNCHRONISATION
    a_besoin_sync = db.Column(db.Boolean, default=True)
    derniere_sync_organigramme = db.Column(db.DateTime)
    nb_etapes = db.Column(db.Integer, default=0)
    nb_liens = db.Column(db.Integer, default=0)

    # CHAMPS POUR ORGANIGRAMME FLUIDE
    largeur_canvas = db.Column(db.Integer, default=2000)
    hauteur_canvas = db.Column(db.Integer, default=1500)
    zoom_par_defaut = db.Column(db.Float, default=1.0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    direction = db.relationship('Direction', back_populates='processus')
    service = db.relationship('Service', back_populates='processus')
    responsable = db.relationship('User', back_populates='processus_geres')
    etapes = db.relationship('EtapeProcessus', back_populates='processus', lazy=True, cascade='all, delete-orphan')
    zones_risque = db.relationship('ZoneRisqueProcessus', back_populates='processus', lazy=True)
    controles = db.relationship('ControleProcessus', back_populates='processus', lazy=True)
    liens = db.relationship('LienProcessus', back_populates='processus', lazy=True, cascade='all, delete-orphan')

# -------------------- VEILLE REGLEMENTAIRE --------------------
class VeilleReglementaire(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text)
    reference = db.Column(db.String(100))
    type_reglementation = db.Column(db.String(100))
    organisme_emetteur = db.Column(db.String(200))
    date_publication = db.Column(db.Date)
    date_application = db.Column(db.Date)
    statut = db.Column(db.String(20), default='en_vigueur')
    impact_estime = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, default=True)  # Nouveau
    is_archived = db.Column(db.Boolean, default=False)  # Nouveau
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)  # Nouveau

    createur = db.relationship('User', back_populates='veilles_crees', foreign_keys=[created_by])
    actions = db.relationship('ActionConformite', back_populates='veille', lazy=True)
    documents = db.relationship('VeilleDocument', back_populates='veille', lazy=True)  # Nouveau

# -------------------- ACTION CONFORMITE --------------------
class ActionConformite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    veille_id = db.Column(db.Integer, db.ForeignKey('veille_reglementaire.id'))
    description = db.Column(db.Text, nullable=False)
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    date_echeance = db.Column(db.Date)
    statut = db.Column(db.String(20), default='a_faire')
    date_accomplissement = db.Column(db.Date)
    commentaire = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # AJOUTER CES DEUX CHAMPS :
    is_active = db.Column(db.Boolean, default=True)
    is_archived = db.Column(db.Boolean, default=False)

    veille = db.relationship('VeilleReglementaire', back_populates='actions')
    responsable = db.relationship('User', back_populates='actions_conformite', foreign_keys=[responsable_id])

# -------------------- VEILLE DOCUMENT --------------------
class VeilleDocument(db.Model):  # Nouveau
    id = db.Column(db.Integer, primary_key=True)
    veille_id = db.Column(db.Integer, db.ForeignKey('veille_reglementaire.id'))
    nom_fichier = db.Column(db.String(255), nullable=False)
    nom_original = db.Column(db.String(255), nullable=False)
    type_fichier = db.Column(db.String(50))
    taille = db.Column(db.Integer)  # Taille en octets
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    veille = db.relationship('VeilleReglementaire', back_populates='documents')
    uploader = db.relationship('User', back_populates='documents_veille')

# -------------------- AUDIT --------------------
class Audit(db.Model):
    __tablename__ = 'audits'
    
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(50), unique=True, nullable=False)
    titre = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    type_audit = db.Column(db.String(50), nullable=False)
    
    # Dates
    date_debut_prevue = db.Column(db.Date)
    date_fin_prevue = db.Column(db.Date)
    date_debut_reelle = db.Column(db.Date)
    date_fin_reelle = db.Column(db.Date)
    
    # Statuts
    statut = db.Column(db.String(50), default='planifie')
    sous_statut = db.Column(db.String(50), default='planification')
    
    # Informations supplémentaires
    portee = db.Column(db.Text)
    objectifs = db.Column(db.Text)
    criteres = db.Column(db.Text)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'))
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    equipe_audit_ids = db.Column(db.String(500))
    participants_ids = db.Column(db.String(500))
    observateurs_ids = db.Column(db.String(500))
    parties_prenantes = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_archived = db.Column(db.Boolean, default=False)
    archived_at = db.Column(db.DateTime)
    archived_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    # Membres externes
    membres_externes = db.Column(db.JSON, nullable=True, default=list)
    
    # RELATIONS SIMPLIFIÉES ET CORRIGÉES
    # Supprimez les backref en conflit
    processus = db.relationship('Processus', backref='audits')
    responsable = db.relationship('User', foreign_keys=[responsable_id], 
                                  backref='audits_dont_je_suis_responsable')
    
    # Pour created_by et archived_by, utilisez viewonly=True ou supprimez les backref
    createur = db.relationship('User', foreign_keys=[created_by], 
                              backref='audits_que_jai_crees', viewonly=True)
    
    archiveur = db.relationship('User', foreign_keys=[archived_by], 
                               backref='audits_que_jai_archives', viewonly=True)
    
    # Relations avec les autres modèles - utilisez back_populates au lieu de backref
    constatations = db.relationship('Constatation', 
                                    back_populates='audit', 
                                    lazy=True, 
                                    cascade='all, delete-orphan')
    
    recommandations = db.relationship('Recommandation', 
                                      back_populates='audit', 
                                      lazy=True, 
                                      cascade='all, delete-orphan')
    
    plans_action = db.relationship('PlanAction', 
                                   back_populates='audit', 
                                   lazy=True, 
                                   cascade='all, delete-orphan')
    
    # Relation avec AuditRisque
    audit_risques = db.relationship('AuditRisque', 
                                    back_populates='audit', 
                                    lazy=True, 
                                    cascade='all, delete-orphan')
    
    # Méthodes pour gérer l'équipe
    def get_equipe_audit(self):
        """Retourne la liste des utilisateurs de l'équipe d'audit"""
        if self.equipe_audit_ids:
            try:
                ids = [int(id.strip()) for id in self.equipe_audit_ids.split(',') if id.strip()]
                if ids:
                    return User.query.filter(User.id.in_(ids)).all()
            except (ValueError, AttributeError):
                return []
        return []
    
    def get_equipe_complete(self):
        """Retourne l'équipe complète"""
        equipe = []
        
        # Utilisateurs avec compte
        users = self.get_equipe_audit()
        for user in users:
            equipe.append({
                'id': user.id,
                'nom': user.nom or '',
                'prenom': user.prenom or '',
                'username': user.username,
                'email': user.email,
                'role': user.role,
                'department': user.department,
                'type': 'utilisateur'
            })
        
        # Membres externes
        if self.membres_externes:
            for membre in self.membres_externes:
                equipe.append({
                    'id': f"ext_{len(equipe)}",
                    'nom': membre.get('nom', ''),
                    'prenom': membre.get('prenom', ''),
                    'email': membre.get('email', ''),
                    'fonction': membre.get('fonction', ''),
                    'organisation': membre.get('organisation', ''),
                    'type': 'externe'
                })
        
        return equipe
    
    def ajouter_membre_externe(self, nom, prenom, email, fonction='', organisation=''):
        """Ajoute un membre externe"""
        if not self.membres_externes:
            self.membres_externes = []
        
        nouveau_membre = {
            'nom': nom,
            'prenom': prenom,
            'email': email,
            'fonction': fonction,
            'organisation': organisation
        }
        
        self.membres_externes.append(nouveau_membre)
        return nouveau_membre
    
    def supprimer_membre_externe(self, index):
        """Supprime un membre externe"""
        if self.membres_externes and 0 <= index < len(self.membres_externes):
            return self.membres_externes.pop(index)
        return None
    
    def supprimer_utilisateur_equipe(self, user_id):
        """Supprime un utilisateur de l'équipe"""
        if self.equipe_audit_ids:
            try:
                ids = [int(id.strip()) for id in self.equipe_audit_ids.split(',') if id.strip()]
                if user_id in ids:
                    ids.remove(user_id)
                    
                    if ids:
                        self.equipe_audit_ids = ','.join(str(id) for id in ids)
                    else:
                        self.equipe_audit_ids = ''
                    
                    return True
            except (ValueError, AttributeError):
                pass
        return False
    
    # Calcul des statistiques
    @property
    def progression_globale(self):
        """Progression globale de l'audit basée sur les constatations"""
        if not self.constatations:
            return 0
        
        points_obtenus = 0
        for constat in self.constatations:
            if constat.statut == 'clos':
                points_obtenus += 100
            elif constat.statut == 'en_cours':
                points_obtenus += 50
            elif constat.statut == 'a_valider':
                points_obtenus += 25
        
        total_points = len(self.constatations) * 100
        if total_points == 0:
            return 0
        
        progression = (points_obtenus / total_points) * 100
        return round(progression, 2)
    
    @property
    def taux_realisation_recommandations(self):
        """Taux de réalisation des recommandations"""
        if not self.recommandations:
            return 0
        
        recommandations_terminees = sum(1 for r in self.recommandations if r.statut == 'termine')
        taux = (recommandations_terminees / len(self.recommandations)) * 100 if self.recommandations else 0
        return round(taux, 2)
    
    @property
    def taux_realisation_plans(self):
        """Taux de réalisation des plans d'action"""
        if not self.plans_action:
            return 0
        
        plans_termines = len([p for p in self.plans_action if p.statut == 'termine'])
        taux = (plans_termines / len(self.plans_action)) * 100
        return round(taux, 2)
    
    @property
    def score_global(self):
        """Score global de l'audit - Moyenne pondérée"""
        if not self.constatations and not self.recommandations and not self.plans_action:
            return 0
        
        poids = {
            'progression': 0.4,
            'recommandations': 0.4,
            'plans': 0.2
        }
        
        score = (
            self.progression_globale * poids['progression'] +
            self.taux_realisation_recommandations * poids['recommandations'] +
            self.taux_realisation_plans * poids['plans']
        )
        
        return min(round(score, 2), 100)
    
    @property
    def couleur_progression(self):
        """Retourne la couleur Bootstrap en fonction du score"""
        score = self.score_global
        if score >= 80:
            return 'success'
        elif score >= 60:
            return 'info'
        elif score >= 40:
            return 'warning'
        else:
            return 'danger'
    
    @property
    def pourcentage_completion(self):
        """Pourcentage de completion basé sur les dates"""
        if not self.date_debut_reelle or not self.date_fin_prevue:
            return 0
        
        if self.date_fin_reelle:
            return 100
        
        aujourdhui = datetime.utcnow().date()
        
        if aujourdhui < self.date_debut_reelle:
            return 0
        
        if aujourdhui > self.date_fin_prevue:
            return 100
        
        duree_totale = (self.date_fin_prevue - self.date_debut_reelle).days
        duree_ecoulee = (aujourdhui - self.date_debut_reelle).days
        
        if duree_totale <= 0:
            return 100
        
        pourcentage = (duree_ecoulee / duree_totale) * 100
        return min(round(pourcentage, 2), 100)
    
    def get_participants(self):
        """Retourne la liste des participants"""
        if self.participants_ids:
            try:
                ids = [int(id.strip()) for id in self.participants_ids.split(',') if id.strip()]
                if ids:
                    return User.query.filter(User.id.in_(ids)).all()
            except (ValueError, AttributeError):
                return []
        return []
    
    def get_observateurs(self):
        """Retourne la liste des observateurs"""
        if self.observateurs_ids:
            try:
                ids = [int(id.strip()) for id in self.observateurs_ids.split(',') if id.strip()]
                if ids:
                    return User.query.filter(User.id.in_(ids)).all()
            except (ValueError, AttributeError):
                return []
        return []
    
    def get_risques_lies(self):
        """Retourne tous les risques liés à cet audit"""
        risques = []
        risques_ids = set()
        
        # Via les recommandations
        for recommandation in self.recommandations:
            if recommandation.risque_id and recommandation.risque_id not in risques_ids:
                risque = Risque.query.get(recommandation.risque_id)
                if risque:
                    risques.append(risque)
                    risques_ids.add(recommandation.risque_id)
        
        # Via les plans d'action
        for plan in self.plans_action:
            if plan.risque_id and plan.risque_id not in risques_ids:
                risque = Risque.query.get(plan.risque_id)
                if risque:
                    risques.append(risque)
                    risques_ids.add(plan.risque_id)
        
        # Via la table d'association directe
        for audit_risque in self.audit_risques:
            if audit_risque.risque_id and audit_risque.risque_id not in risques_ids:
                risque = Risque.query.get(audit_risque.risque_id)
                if risque:
                    risques.append(risque)
                    risques_ids.add(audit_risque.risque_id)
        
        return risques
    
    def get_statut_display(self):
        """Retourne le statut formaté pour l'affichage"""
        statuts = {
            'planifie': 'Planifié',
            'en_cours': 'En cours',
            'termine': 'Terminé',
            'suspendu': 'Suspendu',
            'annule': 'Annulé'
        }
        return statuts.get(self.statut, self.statut)
    
    def get_sous_statut_display(self):
        """Retourne le sous-statut formaté"""
        sous_statuts = {
            'planification': 'Planification',
            'preparation': 'Préparation',
            'execution': 'Exécution',
            'rapport': 'Rapport',
            'suivi': 'Suivi',
            'cloture': 'Clôture'
        }
        return sous_statuts.get(self.sous_statut, self.sous_statut)
    
    def update_progression(self):
        """Met à jour automatiquement le statut en fonction de la progression"""
        if self.date_fin_reelle:
            self.statut = 'termine'
        elif self.date_debut_reelle and not self.date_fin_reelle:
            self.statut = 'en_cours'
        
        # Mise à jour du sous-statut basé sur la progression
        progression = self.score_global
        if progression >= 90:
            self.sous_statut = 'cloture'
        elif progression >= 70:
            self.sous_statut = 'suivi'
        elif progression >= 40:
            self.sous_statut = 'rapport'
        elif progression >= 20:
            self.sous_statut = 'execution'
        elif progression > 0:
            self.sous_statut = 'preparation'
        else:
            self.sous_statut = 'planification'
    
    def __repr__(self):
        return f'<Audit {self.reference}: {self.titre}>'
# -------------------- AUDIT RISQUE - CORRIGÉ --------------------
class AuditRisque(db.Model):
    __tablename__ = 'audit_risques'
    
    id = db.Column(db.Integer, primary_key=True)
    audit_id = db.Column(db.Integer, db.ForeignKey('audits.id'), nullable=False)  # 'audits.id' au lieu de 'audit.id'
    risque_id = db.Column(db.Integer, db.ForeignKey('risques.id'), nullable=False)
    impact_audit = db.Column(db.String(50))  # aggravé, réduit, neutre
    commentaire = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relations corrigées
    audit = db.relationship('Audit', back_populates='audit_risques')
    risque = db.relationship('Risque', backref='audit_associations')

# -------------------- CONSTATATION - CORRIGÉ ET COMPLET --------------------
class Constatation(db.Model):
    __tablename__ = 'constatations'
    
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    type_constatation = db.Column(db.String(50), nullable=False)
    gravite = db.Column(db.String(50))
    # Nouveaux champs
    criticite = db.Column(db.String(50))  # mineure, majeure, critique
    processus_concerne = db.Column(db.String(200))
    cause_racine = db.Column(db.Text)  # Méthode 5 Why
    documents_justificatifs = db.Column(db.Text)
    # Workflow intelligent
    statut = db.Column(db.String(50), default='a_analyser')  # a_analyser, a_valider, en_action, clos
    # Fichiers joints
    fichiers_ids = db.Column(db.String(500))  # Références aux fichiers
    preuves = db.Column(db.Text)
    audit_id = db.Column(db.Integer, db.ForeignKey('audits.id'), nullable=False)  # 'audits.id'
    risque_id = db.Column(db.Integer, db.ForeignKey('risques.id'))
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_archived = db.Column(db.Boolean, default=False)
    
    # Relations corrigées
    audit = db.relationship('Audit', back_populates='constatations')
    risque = db.relationship('Risque', backref='constatations')
    createur = db.relationship('User', foreign_keys=[created_by])
    recommandations = db.relationship('Recommandation', back_populates='constatation', lazy=True)
    
    @property
    def couleur_criticite(self):
        return {
            'mineure': 'info',
            'moyenne': 'warning',
            'majeure': 'danger',
            'critique': 'dark'
        }.get(self.criticite or 'mineure', 'secondary')
    
    @property
    def get_preuves_list(self):
        """Retourne la liste des preuves sous forme de liste Python"""
        if self.preuves:
            # Si les preuves sont stockées séparées par des virgules
            return [p.strip() for p in self.preuves.split(',') if p.strip()]
        return []
    
    def get_fichiers_list(self):
        """Retourne la liste des IDs de fichiers"""
        if self.fichiers_ids:
            try:
                return [int(id.strip()) for id in self.fichiers_ids.split(',') if id.strip()]
            except (ValueError, AttributeError):
                return []
        return []
    
    @property
    def nb_preuves(self):
        """Retourne le nombre de preuves"""
        return len(self.get_preuves_list)
    
    @property
    def nb_fichiers(self):
        """Retourne le nombre de fichiers joints"""
        return len(self.get_fichiers_list())
    
    @property
    def get_couleur_statut(self):
        """Couleur Bootstrap pour le statut"""
        couleurs = {
            'a_analyser': 'secondary',
            'a_valider': 'warning',
            'en_action': 'info',
            'clos': 'success'
        }
        return couleurs.get(self.statut, 'light')
    
    def ajouter_preuve(self, nom_fichier):
        """Ajoute une preuve à la constatation"""
        if not self.preuves:
            self.preuves = nom_fichier
        else:
            preuves_list = self.get_preuves_list
            if nom_fichier not in preuves_list:
                preuves_list.append(nom_fichier)
                self.preuves = ','.join(preuves_list)
    
    def supprimer_preuve(self, nom_fichier):
        """Supprime une preuve de la constatation"""
        if self.preuves:
            preuves_list = self.get_preuves_list
            if nom_fichier in preuves_list:
                preuves_list.remove(nom_fichier)
                self.preuves = ','.join(preuves_list) if preuves_list else None
                return True
        return False
    
    def archiver(self, utilisateur_id=None):
        """Archive la constatation"""
        self.is_archived = True
        self.updated_at = datetime.utcnow()
    
    def restaurer(self):
        """Restaurer une constatation archivée"""
        self.is_archived = False
        self.updated_at = datetime.utcnow()
    
    def __repr__(self):
        return f'<Constatation {self.reference}: {self.description[:50]}...>'

# -------------------- RECOMMANDATION - CORRIGÉ ET COMPLET --------------------
class Recommandation(db.Model):
    __tablename__ = 'recommandations'
    
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    type_recommandation = db.Column(db.String(50), nullable=False)
    # Nouvelle typologie
    categorie = db.Column(db.String(50))  # conformite_reglementaire, amelioration_continue, reduction_risque, optimisation_processus, securite
    delai_mise_en_oeuvre = db.Column(db.String(50))
    date_echeance = db.Column(db.Date)
    # Priorisation
    urgence = db.Column(db.Integer, default=1)  # 1-5
    impact_operationnel = db.Column(db.Integer, default=1)  # 1-5
    score_priorite = db.Column(db.Integer, default=0)  # Calculé automatiquement
    statut = db.Column(db.String(50), default='a_traiter')
    taux_avancement = db.Column(db.Integer, default=0)
    audit_id = db.Column(db.Integer, db.ForeignKey('audits.id'), nullable=False)  # 'audits.id'
    constatation_id = db.Column(db.Integer, db.ForeignKey('constatations.id'))
    risque_id = db.Column(db.Integer, db.ForeignKey('risques.id'), nullable=True)
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relations corrigées
    audit = db.relationship('Audit', back_populates='recommandations')
    constatation = db.relationship('Constatation', back_populates='recommandations')
    risque = db.relationship('Risque', backref='recommandations')
    responsable = db.relationship('User', foreign_keys=[responsable_id])
    createur = db.relationship('User', foreign_keys=[created_by])
    plan_action = db.relationship('PlanAction', back_populates='recommandation', uselist=False, lazy=True)
    historique = db.relationship('HistoriqueRecommandation', backref='recommandation', lazy=True, cascade='all, delete-orphan')
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Calculer automatiquement le score de priorité
        self.calculer_score_priorite()
    
    def calculer_score_priorite(self):
        """Calcule automatiquement le score de priorité"""
        # Calcul basique : urgence (40%) + impact (60%)
        score = (self.urgence * 0.4 + self.impact_operationnel * 0.6) * 20
        
        # Ajouter un bonus si un risque est associé
        if self.risque and hasattr(self.risque, 'evaluations') and self.risque.evaluations:
            try:
                derniere_eval = sorted(self.risque.evaluations, key=lambda x: x.created_at)[-1]
                score += derniere_eval.score_risque * 0.2
            except (IndexError, AttributeError):
                pass
        
        self.score_priorite = min(100, int(score))
        return self.score_priorite
    
    @property
    def couleur_statut(self):
        """Couleur Bootstrap pour le statut"""
        couleurs = {
            'a_traiter': 'secondary',
            'en_cours': 'warning',
            'termine': 'success',
            'retarde': 'danger',
            'annule': 'dark'
        }
        return couleurs.get(self.statut, 'light')
    
    @property
    def est_en_retard(self):
        """Vérifie si la recommandation est en retard"""
        if not self.date_echeance or self.statut == 'termine':
            return False
        return datetime.utcnow().date() > self.date_echeance
    
    def changer_statut(self, nouveau_statut, utilisateur_id, commentaire=None):
        """Change le statut et enregistre dans l'historique"""
        ancien_statut = self.statut
        self.statut = nouveau_statut
        
        # Enregistrer dans l'historique
        historique = HistoriqueRecommandation(
            recommandation_id=self.id,
            action='changement_statut',
            details={
                'ancien_statut': ancien_statut,
                'nouveau_statut': nouveau_statut,
                'commentaire': commentaire,
                'date': datetime.utcnow().isoformat()
            },
            utilisateur_id=utilisateur_id
        )
        db.session.add(historique)
        
        # Si le statut est 'termine', mettre le taux à 100%
        if nouveau_statut == 'termine':
            self.taux_avancement = 100
    
    def mettre_a_jour_avancement(self, nouveau_taux, utilisateur_id):
        """Met à jour le taux d'avancement"""
        ancien_taux = self.taux_avancement
        self.taux_avancement = min(100, max(0, nouveau_taux))
        
        # Enregistrer dans l'historique
        historique = HistoriqueRecommandation(
            recommandation_id=self.id,
            action='mise_a_jour_avancement',
            details={
                'ancien_taux': ancien_taux,
                'nouveau_taux': self.taux_avancement,
                'date': datetime.utcnow().isoformat()
            },
            utilisateur_id=utilisateur_id
        )
        db.session.add(historique)
        
        # Si 100%, suggérer de changer le statut
        if self.taux_avancement == 100 and self.statut != 'termine':
            self.statut = 'termine'
    
    def __repr__(self):
        return f'<Recommandation {self.reference}: {self.description[:50]}...>'

# -------------------- HISTORIQUE RECOMMANDATION - CORRIGÉ --------------------
class HistoriqueRecommandation(db.Model):
    __tablename__ = 'historique_recommandations'
    
    id = db.Column(db.Integer, primary_key=True)
    recommandation_id = db.Column(db.Integer, db.ForeignKey('recommandations.id'), nullable=False)
    action = db.Column(db.String(50), nullable=False)  # creation, modification, changement_statut, changement_responsable, prolongation
    details = db.Column(db.JSON)  # Stocke les changements
    utilisateur_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    utilisateur = db.relationship('User')
    
    @property
    def get_action_display(self):
        """Retourne l'action formatée"""
        actions = {
            'creation': 'Création',
            'modification': 'Modification',
            'changement_statut': 'Changement de statut',
            'changement_responsable': 'Changement de responsable',
            'prolongation': 'Prolongation',
            'mise_a_jour_avancement': 'Mise à jour avancement'
        }
        return actions.get(self.action, self.action)
    
    def __repr__(self):
        return f'<HistoriqueReco {self.action} pour rec {self.recommandation_id}>'

# -------------------- PLAN ACTION - CORRIGÉ ET COMPLET --------------------
class PlanAction(db.Model):
    __tablename__ = 'plans_action'
    
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(50), nullable=False)
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    date_debut = db.Column(db.Date)
    date_fin_prevue = db.Column(db.Date)
    date_fin_reelle = db.Column(db.Date)
    statut = db.Column(db.String(50), default='en_attente')
    pourcentage_realisation = db.Column(db.Integer, default=0)
    # Évaluation finale
    efficacite = db.Column(db.String(50))  # efficace, partiellement_efficace, inefficace
    score_efficacite = db.Column(db.Integer)  # 0-100
    commentaire_evaluation = db.Column(db.Text)
    # Relations multiples
    audit_id = db.Column(db.Integer, db.ForeignKey('audits.id'), nullable=False)  # 'audits.id'
    recommandation_id = db.Column(db.Integer, db.ForeignKey('recommandations.id'))
    risque_id = db.Column(db.Integer, db.ForeignKey('risques.id'))
    constatations_ids = db.Column(db.String(500))  # Plusieurs constats peuvent être liés
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_archived = db.Column(db.Boolean, default=False)
    
    # Relations corrigées
    audit = db.relationship('Audit', back_populates='plans_action')
    recommandation = db.relationship('Recommandation', back_populates='plan_action')
    risque = db.relationship('Risque', backref='plans_action')
    responsable = db.relationship('User', foreign_keys=[responsable_id])
    createur = db.relationship('User', foreign_keys=[created_by])
    sous_actions = db.relationship('SousAction', backref='plan_action', lazy=True, cascade='all, delete-orphan')
    etapes = db.relationship('EtapePlanAction', backref='plan_action', lazy=True, cascade='all, delete-orphan')
    
    @property
    def progression_reelle(self):
        """Calcule la progression réelle basée sur les sous-actions"""
        if not self.sous_actions:
            return self.pourcentage_realisation
        
        total = len(self.sous_actions)
        if total == 0:
            return 0
        
        total_progression = sum(s.pourcentage_realisation for s in self.sous_actions)
        return round(total_progression / total)
    
    @property
    def est_en_retard(self):
        """Vérifie si le plan est en retard"""
        if not self.date_fin_prevue or self.statut == 'termine':
            return False
        return datetime.utcnow().date() > self.date_fin_prevue
    
    @property
    def couleur_statut(self):
        """Couleur Bootstrap pour le statut"""
        couleurs = {
            'en_attente': 'secondary',
            'planifie': 'info',
            'en_cours': 'warning',
            'termine': 'success',
            'suspendu': 'dark',
            'annule': 'danger'
        }
        return couleurs.get(self.statut, 'light')
    
    def get_constatations_list(self):
        """Retourne la liste des IDs de constatations"""
        if self.constatations_ids:
            try:
                return [int(id.strip()) for id in self.constatations_ids.split(',') if id.strip()]
            except (ValueError, AttributeError):
                return []
        return []
    
    def ajouter_constatation(self, constatation_id):
        """Ajoute une constatation au plan"""
        constatations_list = self.get_constatations_list()
        if constatation_id not in constatations_list:
            constatations_list.append(constatation_id)
            self.constatations_ids = ','.join(str(id) for id in constatations_list)
    
    def terminer(self, score_efficacite=None, commentaire=None):
        """Termine le plan d'action"""
        self.statut = 'termine'
        self.date_fin_reelle = datetime.utcnow().date()
        self.pourcentage_realisation = 100
        
        if score_efficacite is not None:
            self.score_efficacite = score_efficacite
            if score_efficacite >= 80:
                self.efficacite = 'efficace'
            elif score_efficacite >= 50:
                self.efficacite = 'partiellement_efficace'
            else:
                self.efficacite = 'inefficace'
        
        if commentaire:
            self.commentaire_evaluation = commentaire
        
        self.updated_at = datetime.utcnow()
    
    def calculer_efficacite(self):
        """Calcule automatiquement l'efficacité si possible"""
        if self.recommandation and self.recommandation.risque:
            # Logique de calcul d'efficacité basée sur la réduction du risque
            pass
        return None
    
    def __repr__(self):
        return f'<PlanAction {self.reference}: {self.nom}>'

# -------------------- SOUS ACTION - CORRIGÉ --------------------
class SousAction(db.Model):
    __tablename__ = 'sous_actions'
    
    id = db.Column(db.Integer, primary_key=True)
    plan_action_id = db.Column(db.Integer, db.ForeignKey('plans_action.id'), nullable=False)  # 'plans_action.id'
    reference = db.Column(db.String(50))
    description = db.Column(db.Text, nullable=False)
    date_debut = db.Column(db.Date)
    date_fin_prevue = db.Column(db.Date)
    date_fin_reelle = db.Column(db.Date)
    pourcentage_realisation = db.Column(db.Integer, default=0)
    statut = db.Column(db.String(50), default='a_faire')
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    responsable = db.relationship('User')
    
    @property
    def est_en_retard(self):
        """Vérifie si la sous-action est en retard"""
        if not self.date_fin_prevue or self.statut == 'termine':
            return False
        return datetime.utcnow().date() > self.date_fin_prevue
    
    @property
    def couleur_statut(self):
        """Couleur Bootstrap pour le statut"""
        couleurs = {
            'a_faire': 'secondary',
            'en_cours': 'warning',
            'termine': 'success',
            'retarde': 'danger'
        }
        return couleurs.get(self.statut, 'light')
    
    def terminer(self):
        """Termine la sous-action"""
        self.statut = 'termine'
        self.pourcentage_realisation = 100
        self.date_fin_reelle = datetime.utcnow().date()
        self.updated_at = datetime.utcnow()

# -------------------- ETAPE PLAN ACTION - CORRIGÉ --------------------
class EtapePlanAction(db.Model):
    __tablename__ = 'etapes_plan_action'
    
    id = db.Column(db.Integer, primary_key=True)
    plan_action_id = db.Column(db.Integer, db.ForeignKey('plans_action.id'), nullable=False)  # 'plans_action.id'
    ordre = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text, nullable=False)
    date_echeance = db.Column(db.Date)
    statut = db.Column(db.String(50), default='a_faire')
    responsable_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    responsable = db.relationship('User', foreign_keys=[responsable_id])
    
    @property
    def couleur_statut(self):
        """Couleur Bootstrap pour le statut"""
        couleurs = {
            'a_faire': 'secondary',
            'en_cours': 'warning',
            'termine': 'success',
            'retarde': 'danger'
        }
        return couleurs.get(self.statut, 'light')

# -------------------- MATRICE MATURITE - CORRIGÉ --------------------
class MatriceMaturite(db.Model):
    __tablename__ = 'matrices_maturite'
    
    id = db.Column(db.Integer, primary_key=True)
    audit_id = db.Column(db.Integer, db.ForeignKey('audits.id'), nullable=False)  # 'audits.id'
    exigence = db.Column(db.String(200), nullable=False)
    niveau_conformite = db.Column(db.String(50))  # conforme, partiellement_conforme, non_conforme, non_applicable
    commentaire = db.Column(db.Text)
    risques_associes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    audit = db.relationship('Audit', backref='matrices_maturite')
    
    @property
    def couleur_niveau(self):
        """Couleur Bootstrap pour le niveau de conformité"""
        couleurs = {
            'conforme': 'success',
            'partiellement_conforme': 'warning',
            'non_conforme': 'danger',
            'non_applicable': 'info'
        }
        return couleurs.get(self.niveau_conformite, 'secondary')

# -------------------- JOURNAL AUDIT - CORRIGÉ --------------------
class JournalAudit(db.Model):
    __tablename__ = 'journaux_audit'
    
    id = db.Column(db.Integer, primary_key=True)
    audit_id = db.Column(db.Integer, db.ForeignKey('audits.id'), nullable=False)  # 'audits.id'
    action = db.Column(db.String(100), nullable=False)  # creation_constat, modification_reco, upload_fichier, retard_plan, validation
    details = db.Column(db.JSON)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    signature = db.Column(db.String(500))  # Signature numérique
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relations
    audit = db.relationship('Audit', backref='journal_entries')
    utilisateur = db.relationship('User')
    
    @property
    def get_action_display(self):
        """Retourne l'action formatée"""
        actions = {
            'creation_constat': 'Création de constatation',
            'modification_reco': 'Modification de recommandation',
            'upload_fichier': 'Upload de fichier',
            'retard_plan': 'Retard de plan',
            'validation': 'Validation',
            'changement_statut': 'Changement de statut',
            'ajout_membre': 'Ajout de membre',
            'suppression_membre': 'Suppression de membre'
        }
        return actions.get(self.action, self.action)
    
    def creer_entree(self, audit_id, action, details, utilisateur_id):
        """Crée une entrée dans le journal"""
        self.audit_id = audit_id
        self.action = action
        self.details = details
        self.utilisateur_id = utilisateur_id
        self.created_at = datetime.utcnow()


# -------------------- HISTORIQUE MODIFICATION --------------------
class HistoriqueModification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    entite_type = db.Column(db.String(50))
    entite_id = db.Column(db.Integer)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    modifications = db.Column(db.JSON)
    date_modification = db.Column(db.DateTime, default=datetime.utcnow)
    
    utilisateur = db.relationship('User')

# -------------------- ALERTE --------------------
class Alerte(db.Model):
    __tablename__ = 'alertes'
    
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50))
    gravite = db.Column(db.String(20))
    titre = db.Column(db.String(200))
    description = db.Column(db.Text)
    entite_type = db.Column(db.String(50))
    entite_id = db.Column(db.Integer)
    est_lue = db.Column(db.Boolean, default=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    createur = db.relationship('User', backref='alertes_crees')

# ==================== MODÈLES POUR ORGANIGRAMME FLUIDE ====================

class ZoneRisqueOrganigramme(db.Model):
    """Zones de risque positionnées sur l'organigramme"""
    id = db.Column(db.Integer, primary_key=True)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'))
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    type_risque = db.Column(db.String(100))
    niveau_risque = db.Column(db.String(20), default='moyen')
    couleur = db.Column(db.String(20), default='#ffeb3b')
    etapes_associees = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    processus = db.relationship('Processus', backref='zones_risque_organigramme')

class PointDecision(db.Model):
    """Points de décision (losanges) pour les embranchements"""
    id = db.Column(db.Integer, primary_key=True)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'))
    etape_id = db.Column(db.Integer, db.ForeignKey('etape_processus.id'))
    question = db.Column(db.String(300), nullable=False)
    position_x = db.Column(db.Integer, default=0)
    position_y = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    processus = db.relationship('Processus', backref='points_decision')
    etape = db.relationship('EtapeProcessus', backref='points_decision')

# -------------------- MODÈLES AUDIT COMPLÉMENTAIRES --------------------

class LigneOrganisation(db.Model):
    __tablename__ = 'lignes_organisation'
    
    id = db.Column(db.Integer, primary_key=True)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'), nullable=False)
    type_ligne = db.Column(db.String(20), nullable=False)
    position_x = db.Column(db.Integer, default=0)
    position_y = db.Column(db.Integer, default=0)
    couleur = db.Column(db.String(7), default='#6c757d')
    epaisseur = db.Column(db.Integer, default=2)
    style = db.Column(db.String(20), default='solid')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    processus = db.relationship('Processus', backref=db.backref('lignes_organisation', lazy=True, cascade='all, delete-orphan'))

class TitreOrganisation(db.Model):
    __tablename__ = 'titres_organisation'
    
    id = db.Column(db.Integer, primary_key=True)
    processus_id = db.Column(db.Integer, db.ForeignKey('processus.id'), nullable=False)
    texte = db.Column(db.String(200), nullable=False)
    position_x = db.Column(db.Integer, default=0)
    position_y = db.Column(db.Integer, default=0)
    taille_police = db.Column(db.Integer, default=20)
    couleur = db.Column(db.String(7), default='#000000')
    gras = db.Column(db.Boolean, default=False)
    italique = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    processus = db.relationship('Processus', backref=db.backref('titres_organisation', lazy=True, cascade='all, delete-orphan'))

# -------------------- CONFIGURATIONS AUDIT --------------------

class ConfigurationAudit(db.Model):
    """Configuration des paramètres d'audit"""
    __tablename__ = 'configurations_audit'
    
    id = db.Column(db.Integer, primary_key=True)
    nom_config = db.Column(db.String(100), nullable=False, unique=True)
    type_audit = db.Column(db.String(50), nullable=False)
    duree_standard = db.Column(db.Integer, default=30)
    seuil_gravite_min = db.Column(db.Integer, default=3)
    seuil_gravite_max = db.Column(db.Integer, default=5)
    categories_audit = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class TemplateConstatation(db.Model):
    """Templates de constatations prédéfinies"""
    __tablename__ = 'templates_constatations'
    
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(50), nullable=False)
    titre = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    type_constatation = db.Column(db.String(50), nullable=False)
    gravite_defaut = db.Column(db.String(20), default='moyenne')
    processus_concerne = db.Column(db.String(200))
    cause_racine_typique = db.Column(db.Text)
    recommandation_standard = db.Column(db.Text)
    est_actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class TemplateRecommandation(db.Model):
    """Templates de recommandations prédéfinies"""
    __tablename__ = 'templates_recommandations'
    
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    type_recommandation = db.Column(db.String(50), nullable=False)
    delai_mise_en_oeuvre_standard = db.Column(db.String(50))
    responsable_type = db.Column(db.String(50))
    est_actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
class ProcessusActivite(db.Model):
    __tablename__ = 'processus_activite'
    
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    direction_id = db.Column(db.Integer, db.ForeignKey('direction.id'))
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    is_archived = db.Column(db.Boolean, default=False)
    archived_at = db.Column(db.DateTime)
    
    # Relations
    direction = db.relationship('Direction', backref='processus_activites')
    service = db.relationship('Service', backref='processus_activites')
    createur = db.relationship('User', backref='processus_activites_crees')
    elements = db.relationship('ElementLogigramme', backref='activite', cascade='all, delete-orphan', lazy=True)
    liens = db.relationship('LienLogigramme', backref='activite', cascade='all, delete-orphan', lazy=True)

    def archiver(self):
        self.is_archived = True
        self.archived_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()

    def restaurer(self):
        self.is_archived = False
        self.archived_at = None
        self.updated_at = datetime.utcnow()

    def to_dict(self):
        return {
            'id': self.id,
            'nom': self.nom,
            'description': self.description,
            'direction_id': self.direction_id,
            'service_id': self.service_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'created_by': self.created_by,
            'is_archived': self.is_archived,
            'archived_at': self.archived_at.isoformat() if self.archived_at else None,
            'direction': self.direction.nom if self.direction else None,
            'service': self.service.nom if self.service else None
        }

class ElementLogigramme(db.Model):
    __tablename__ = 'element_logigramme'
    id = db.Column(db.Integer, primary_key=True)
    activite_id = db.Column(db.Integer, db.ForeignKey('processus_activite.id'))
    type_element = db.Column(db.String(50), nullable=False)  # 'debut', 'action', 'controle', 'risque', 'fin'
    libelle = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text)
    position_x = db.Column(db.Integer, default=0)
    position_y = db.Column(db.Integer, default=0)
    style = db.Column(db.JSON)  # Pour stocker le style personnalisé
    
    # Relations
    liens_sortants = db.relationship('LienLogigramme', foreign_keys='LienLogigramme.element_source_id', backref='source')
    liens_entrants = db.relationship('LienLogigramme', foreign_keys='LienLogigramme.element_cible_id', backref='cible')

class LienLogigramme(db.Model):
    __tablename__ = 'lien_logigramme'
    id = db.Column(db.Integer, primary_key=True)
    activite_id = db.Column(db.Integer, db.ForeignKey('processus_activite.id'))
    element_source_id = db.Column(db.Integer, db.ForeignKey('element_logigramme.id'))
    element_cible_id = db.Column(db.Integer, db.ForeignKey('element_logigramme.id'))
    libelle = db.Column(db.String(200))
    style = db.Column(db.JSON)  # Pour le style de la ligne

# models.py - AJOUTER CES CLASSES


class ParametreEvaluation(db.Model):
    """Stocke les paramètres d'évaluation"""
    __tablename__ = 'parametres_evaluation'
    
    id = db.Column(db.Integer, primary_key=True)
    categorie = db.Column(db.String(50), nullable=False)  # 'impact', 'probabilite', 'maitrise'
    niveau = db.Column(db.Integer, nullable=False)  # 1 à 5
    nom_court = db.Column(db.String(50), nullable=False)  # 'Négligeable', 'Mineur', etc.
    description_longue = db.Column(db.Text)  # Description détaillée
    couleur_hex = db.Column(db.String(7), default='#28a745')  # Code couleur hex
    ordre = db.Column(db.Integer, default=1)
    est_actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('categorie', 'niveau', name='u_categorie_niveau'),
    )
    
    def __repr__(self):
        return f'<ParametreEvaluation {self.categorie} niveau {self.niveau}>'


class GuideEvaluation(db.Model):  # <-- Changez models.Model par db.Model
    """Stocke le contenu du guide d'évaluation"""
    __tablename__ = 'guide_evaluation'
    
    id = db.Column(db.Integer, primary_key=True)
    section = db.Column(db.String(100), nullable=False)  # 'phase1', 'phase2', 'phase3', 'matrice', 'conseils'
    titre = db.Column(db.String(200))
    contenu = db.Column(db.Text)
    ordre = db.Column(db.Integer, default=1)
    est_actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<GuideEvaluation {self.section}>'


# models.py - AJOUTER CE MODÈLE

# Modèle pour le journal d'activité
class JournalActivite(db.Model):
    """Modèle pour journaliser les activités des utilisateurs"""
    __tablename__ = 'journal_activites'
    
    id = db.Column(db.Integer, primary_key=True)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text)  # Renommez 'description' en 'details'
    entite_type = db.Column(db.String(50))
    entite_id = db.Column(db.Integer)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relation
    utilisateur = db.relationship('User', back_populates='activites',
                                 foreign_keys=[utilisateur_id])
    
    def __repr__(self):
        return f'<JournalActivite {self.action} par utilisateur {self.utilisateur_id}>'


# Modèle pour les templates de permissions
class PermissionTemplate(db.Model):
    """Modèle pour les templates de permissions prédéfinis"""
    __tablename__ = 'permission_templates'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text)
    permissions = db.Column(db.JSON, nullable=False)
    role = db.Column(db.String(20), default='utilisateur')
    is_default = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<PermissionTemplate {self.name}>'


# Modèle pour les logs système
class SystemLog(db.Model):
    """Modèle pour les logs système"""
    __tablename__ = 'system_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    level = db.Column(db.String(20))  # 'info', 'warning', 'error', 'critical'
    module = db.Column(db.String(50))
    message = db.Column(db.Text)
    details = db.Column(db.JSON)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<SystemLog {self.level} - {self.module}>'


# Modèle pour les sessions utilisateur
class UserSession(db.Model):
    """Modèle pour suivre les sessions utilisateur"""
    __tablename__ = 'user_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    session_id = db.Column(db.String(100))
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    login_time = db.Column(db.DateTime, default=datetime.utcnow)
    logout_time = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relation
    user = db.relationship('User')
    
    def __repr__(self):
        return f'<UserSession {self.user_id} - {self.session_id}>'

# -------------------- NOTIFICATION --------------------
class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type_notification = db.Column(db.String(50), nullable=False)  # nouvelle_constatation, nouvelle_recommandation, nouveau_plan, retard, validation, echeance
    titre = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text)
    destinataire_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    entite_type = db.Column(db.String(50))  # audit, constatation, recommandation, plan_action
    entite_id = db.Column(db.Integer)
    est_lue = db.Column(db.Boolean, default=False)
    est_envoyee_email = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    destinataire = db.relationship('User')

# -------------------- CONFIGURATION DES CHAMPS DE RISQUE --------------------
class ConfigurationChampRisque(db.Model):
    __tablename__ = 'configuration_champs_risque'
    
    id = db.Column(db.Integer, primary_key=True)
    nom_technique = db.Column(db.String(100), unique=True, nullable=False)
    nom_affichage = db.Column(db.String(200), nullable=False)
    type_champ = db.Column(db.String(50), nullable=False)
    est_obligatoire = db.Column(db.Boolean, default=False)
    est_actif = db.Column(db.Boolean, default=True)
    ordre_affichage = db.Column(db.Integer, default=0)
    section = db.Column(db.String(50), default='general')
    aide_texte = db.Column(db.Text)
    valeurs_possibles = db.Column(db.JSON)
    regex_validation = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relation pour voir l'utilisation
    champs_personnalises = db.relationship('ChampPersonnaliseRisque', 
                                          backref='configuration', 
                                          lazy=True,
                                          foreign_keys='ChampPersonnaliseRisque.nom_technique',
                                          primaryjoin='ConfigurationChampRisque.nom_technique==ChampPersonnaliseRisque.nom_technique')
    
    def __repr__(self):
        return f'<ConfigurationChampRisque {self.nom_technique} ({self.nom_affichage})>'
    
    def to_dict(self):
        """Convertit l'objet en dictionnaire pour JSON"""
        return {
            'id': self.id,
            'nom_technique': self.nom_technique,
            'nom_affichage': self.nom_affichage,
            'type_champ': self.type_champ,
            'est_obligatoire': self.est_obligatoire,
            'est_actif': self.est_actif,
            'ordre_affichage': self.ordre_affichage,
            'section': self.section,
            'aide_texte': self.aide_texte,
            'valeurs_possibles': self.valeurs_possibles,
            'regex_validation': self.regex_validation,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    @property
    def is_select_type(self):
        """Retourne True si le champ est de type liste déroulante ou multiple"""
        return self.type_champ in ['select', 'multiselect', 'radio']
    
    @property
    def is_text_type(self):
        """Retourne True si le champ est de type texte"""
        return self.type_champ in ['texte', 'textarea']
    
    def get_valeurs_possibles_list(self):
        """Retourne les valeurs possibles sous forme de liste"""
        if not self.valeurs_possibles:
            return []
        
        if isinstance(self.valeurs_possibles, list):
            return self.valeurs_possibles
        
        if isinstance(self.valeurs_possibles, dict):
            # Si c'est un dict avec format {valeur: label}, retourner les valeurs
            return list(self.valeurs_possibles.keys())
        
        # Si c'est une chaîne, essayer de la parser
        try:
            import json
            parsed = json.loads(self.valeurs_possibles)
            if isinstance(parsed, list):
                return parsed
            elif isinstance(parsed, dict):
                return list(parsed.keys())
        except:
            pass
        
        return []
    
    def get_valeurs_possibles_dict(self):
        """Retourne les valeurs possibles sous forme de dictionnaire {valeur: label}"""
        if not self.valeurs_possibles:
            return {}
        
        if isinstance(self.valeurs_possibles, dict):
            return self.valeurs_possibles
        
        if isinstance(self.valeurs_possibles, list):
            # Convertir la liste en dict avec les mêmes valeurs pour clés et labels
            return {item: item for item in self.valeurs_possibles}
        
        # Si c'est une chaîne, essayer de la parser
        try:
            import json
            parsed = json.loads(self.valeurs_possibles)
            if isinstance(parsed, dict):
                return parsed
            elif isinstance(parsed, list):
                return {item: item for item in parsed}
        except:
            pass
        
        return {}
    
    @classmethod
    def get_champs_actifs(cls):
        """Retourne tous les champs actifs triés par ordre d'affichage"""
        return cls.query.filter_by(est_actif=True)\
                        .order_by(cls.ordre_affichage, cls.nom_affichage)\
                        .all()
    
    @classmethod
    def get_champs_par_section(cls):
        """Retourne les champs actifs groupés par section"""
        champs = cls.get_champs_actifs()
        result = {}
        for champ in champs:
            section = champ.section or 'general'
            if section not in result:
                result[section] = []
            result[section].append(champ)
        return result

    
# -------------------- CONFIGURATION DES LISTES DÉROULANTES --------------------
class ConfigurationListeDeroulante(db.Model):
    __tablename__ = 'configuration_listes_deroulantes'
    
    id = db.Column(db.Integer, primary_key=True)
    nom_technique = db.Column(db.String(100), unique=True, nullable=False)  # Ex: 'categories_risque', 'types_risque'
    nom_affichage = db.Column(db.String(200), nullable=False)  # Ex: 'Catégories de risque', 'Types de risque'
    est_multiple = db.Column(db.Boolean, default=False)  # Sélection multiple ou non
    valeurs = db.Column(db.JSON, nullable=False)  # Liste des valeurs [{'valeur': 'x', 'label': 'X'}]
    valeurs_par_defaut = db.Column(db.JSON)  # Valeurs sélectionnées par défaut
    est_actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<ConfigurationListe {self.nom_technique}>'


# -------------------- CHAMPS PERSONNALISÉS DE RISQUE --------------------
class ChampPersonnaliseRisque(db.Model):
    __tablename__ = 'champs_personnalises_risque'
    
    id = db.Column(db.Integer, primary_key=True)
    risque_id = db.Column(db.Integer, db.ForeignKey('risques.id'), nullable=False)
    nom_technique = db.Column(db.String(100), nullable=False)
    type_valeur = db.Column(db.String(20), nullable=False)  # 'string', 'integer', 'boolean', 'date', 'json'
    valeur_string = db.Column(db.Text)
    valeur_integer = db.Column(db.Integer)
    valeur_boolean = db.Column(db.Boolean)
    valeur_date = db.Column(db.DateTime)
    valeur_json = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relation
    risque = db.relationship('Risque', backref=db.backref('champs_personnalises', lazy=True))
    
    def get_valeur(self):
        """Retourne la valeur selon le type"""
        if self.type_valeur == 'string':
            return self.valeur_string
        elif self.type_valeur == 'integer':
            return self.valeur_integer
        elif self.type_valeur == 'boolean':
            return self.valeur_boolean
        elif self.type_valeur == 'date':
            return self.valeur_date
        elif self.type_valeur == 'json':
            return self.valeur_json
        return None
    
    def set_valeur(self, valeur):
        """Définit la valeur selon le type"""
        if isinstance(valeur, str):
            self.type_valeur = 'string'
            self.valeur_string = valeur
        elif isinstance(valeur, int):
            self.type_valeur = 'integer'
            self.valeur_integer = valeur
        elif isinstance(valeur, bool):
            self.type_valeur = 'boolean'
            self.valeur_boolean = valeur
        elif isinstance(valeur, datetime):
            self.type_valeur = 'date'
            self.valeur_date = valeur
        elif isinstance(valeur, (dict, list)):
            self.type_valeur = 'json'
            self.valeur_json = valeur
        else:
            self.type_valeur = 'string'
            self.valeur_string = str(valeur)


# -------------------- FICHIER RISQUE --------------------
class FichierRisque(db.Model):
    __tablename__ = 'fichiers_risque'
    
    id = db.Column(db.Integer, primary_key=True)
    risque_id = db.Column(db.Integer, db.ForeignKey('risques.id'), nullable=False)
    nom_fichier = db.Column(db.String(255), nullable=False)
    chemin_fichier = db.Column(db.String(500), nullable=False)
    type_fichier = db.Column(db.String(100))
    taille = db.Column(db.Integer)  # En octets
    categorie = db.Column(db.String(100))  # 'document', 'image', 'analyse', 'autre'
    description = db.Column(db.Text)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relations
    risque = db.relationship('Risque', backref=db.backref('fichiers', lazy=True))
    uploader = db.relationship('User', foreign_keys=[uploaded_by])
    
    def __repr__(self):
        return f'<FichierRisque {self.nom_fichier}>'

class FichierKRI(db.Model):
    __tablename__ = 'fichier_kri'
    
    id = db.Column(db.Integer, primary_key=True)
    kri_id = db.Column(db.Integer, db.ForeignKey('kri.id'))
    nom_fichier = db.Column(db.String(255), nullable=False)
    chemin_fichier = db.Column(db.String(500), nullable=False)
    type_fichier = db.Column(db.String(100))
    taille = db.Column(db.Integer)  # Taille en octets
    categorie = db.Column(db.String(50), default='document')
    description = db.Column(db.Text)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relations
    kri = db.relationship('KRI', backref=db.backref('fichiers', lazy=True))
    uploader = db.relationship('User', foreign_keys=[uploaded_by])
    
# ========================
# MODÈLES QUESTIONNAIRE (à ajouter à la fin de models.py)
# ========================

class Questionnaire(db.Model):
    __tablename__ = 'questionnaire'
    
    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    code = db.Column(db.String(50), unique=True, nullable=False)
    instructions = db.Column(db.Text)
    est_actif = db.Column(db.Boolean, default=True)
    est_public = db.Column(db.Boolean, default=False)
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)
    date_modification = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    date_debut = db.Column(db.DateTime)
    date_fin = db.Column(db.DateTime)
    temps_estime = db.Column(db.Integer)  # en minutes
    redirection_url = db.Column(db.String(500))
    
    # Configuration
    autoriser_sauvegarde_partielle = db.Column(db.Boolean, default=True)
    afficher_barre_progression = db.Column(db.Boolean, default=True)
    afficher_numero_questions = db.Column(db.Boolean, default=True)
    randomiser_questions = db.Column(db.Boolean, default=False)
    randomiser_options = db.Column(db.Boolean, default=False)
    limit_une_reponse = db.Column(db.Boolean, default=False)
    collecter_email = db.Column(db.Boolean, default=False)
    collecter_nom = db.Column(db.Boolean, default=False)
    notification_email = db.Column(db.Boolean, default=False)
    email_notification = db.Column(db.String(255))
    confirmation_message = db.Column(db.Text)
    
    # Relations
    categories = db.relationship('QuestionnaireCategorie', back_populates='questionnaire', 
                               cascade='all, delete-orphan', lazy=True, order_by='QuestionnaireCategorie.ordre')
    reponses = db.relationship('ReponseQuestionnaire', back_populates='questionnaire', 
                              cascade='all, delete-orphan', lazy=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    createur = db.relationship('User', foreign_keys=[created_by], backref='questionnaires_crees')
    
    def generer_lien_public(self):
        """Génère un lien public unique pour le questionnaire"""
        return f"/questionnaires/{self.code}/repondre"
    
    def get_stats(self):
        """Retourne les statistiques du questionnaire"""
        total_reponses = len(self.reponses)
        reponses_completes = sum(1 for r in self.reponses if r.statut == 'complet')
        
        return {
            'total_reponses': total_reponses,
            'reponses_completes': reponses_completes,
            'taux_completion': (reponses_completes / total_reponses * 100) if total_reponses > 0 else 0
        }
    
    def __repr__(self):
        return f'<Questionnaire {self.titre}>'


class QuestionnaireCategorie(db.Model):
    __tablename__ = 'questionnaire_categorie'
    
    id = db.Column(db.Integer, primary_key=True)
    questionnaire_id = db.Column(db.Integer, db.ForeignKey('questionnaire.id', ondelete='CASCADE'), nullable=False)
    titre = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    ordre = db.Column(db.Integer, default=0)
    
    # Relations
    questionnaire = db.relationship('Questionnaire', back_populates='categories')
    questions = db.relationship('Question', back_populates='categorie', 
                              cascade='all, delete-orphan', lazy=True, order_by='Question.ordre')
    
    def __repr__(self):
        return f'<Categorie {self.titre}>'

class Question(db.Model):
    __tablename__ = 'question'
    
    TYPES = {
        'text': 'Texte court',
        'textarea': 'Texte long',
        'radio': 'Choix unique',
        'checkbox': 'Choix multiple',
        'select': 'Liste déroulante',
        'date': 'Date',
        'email': 'Email',
        'number': 'Nombre',
        'range': 'Échelle',
        'matrix': 'Matrice',
        'file': 'Fichier',
        'rating': 'Évaluation',
        'yesno': 'Oui/Non'
    }
    
    id = db.Column(db.Integer, primary_key=True)
    categorie_id = db.Column(db.Integer, db.ForeignKey('questionnaire_categorie.id', ondelete='CASCADE'), nullable=False)
    texte = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text)
    type = db.Column(db.String(20), nullable=False, default='text')
    ordre = db.Column(db.Integer, default=0)
    est_obligatoire = db.Column(db.Boolean, default=False)
    validation_regex = db.Column(db.String(500))
    message_validation = db.Column(db.String(500))
    placeholder = db.Column(db.String(200))
    taille_min = db.Column(db.Integer)
    taille_max = db.Column(db.Integer)
    valeurs_min = db.Column(db.Float)
    valeurs_max = db.Column(db.Float)
    pas = db.Column(db.Float)
    unite = db.Column(db.String(50))
    
    # Pour les questions de type évaluation
    echelle_min = db.Column(db.Integer, default=1)
    echelle_max = db.Column(db.Integer, default=5)
    libelle_min = db.Column(db.String(100))
    libelle_max = db.Column(db.String(100))
    
    # Relations
    categorie = db.relationship('QuestionnaireCategorie', back_populates='questions')
    options = db.relationship('OptionQuestion', back_populates='question', 
                            cascade='all, delete-orphan', lazy=True, order_by='OptionQuestion.ordre')
    reponses = db.relationship('ReponseQuestion', back_populates='question', 
                              cascade='all, delete-orphan', lazy=True)
    conditions = db.relationship('ConditionQuestion', 
                                foreign_keys='ConditionQuestion.question_id',
                                back_populates='question',
                                cascade='all, delete-orphan', lazy=True)
    
    def get_type_display(self):
        return self.TYPES.get(self.type, self.type)
    
    def __repr__(self):
        return f'<Question {self.texte[:50]}...>'

    
class OptionQuestion(db.Model):
    __tablename__ = 'option_question'
    
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id', ondelete='CASCADE'), nullable=False)
    valeur = db.Column(db.String(500), nullable=False)
    texte = db.Column(db.String(500), nullable=False)
    ordre = db.Column(db.Integer, default=0)
    score = db.Column(db.Float)
    est_autre = db.Column(db.Boolean, default=False)
    
    # Relation
    question = db.relationship('Question', back_populates='options')
    
    def __repr__(self):
        return f'<Option {self.texte}>'


class ConditionQuestion(db.Model):
    __tablename__ = 'condition_question'
    
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id', ondelete='CASCADE'), nullable=False)
    question_parent_id = db.Column(db.Integer, db.ForeignKey('question.id', ondelete='CASCADE'), nullable=False)
    operateur = db.Column(db.String(20), nullable=False)  # equals, not_equals, contains, greater_than, etc.
    valeur = db.Column(db.String(500), nullable=False)
    
    # Relations avec foreign_keys explicitement spécifiées
    question = db.relationship('Question', foreign_keys=[question_id], 
                               back_populates='conditions')
    question_parent = db.relationship('Question', foreign_keys=[question_parent_id])
    
    def __repr__(self):
        return f'<Condition {self.operateur} {self.valeur}>'

class ReponseQuestionnaire(db.Model):
    __tablename__ = 'reponse_questionnaire'
    
    id = db.Column(db.Integer, primary_key=True)
    questionnaire_id = db.Column(db.Integer, db.ForeignKey('questionnaire.id'), nullable=False)
    session_id = db.Column(db.String(100), nullable=False, index=True)
    date_debut = db.Column(db.DateTime, default=datetime.utcnow)
    date_fin = db.Column(db.DateTime)
    duree = db.Column(db.Integer)  # en secondes
    statut = db.Column(db.String(20), default='en_cours')  # en_cours, complet, abandonne
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    
    # Informations du répondant (si collectées)
    email_repondant = db.Column(db.String(255))
    nom_repondant = db.Column(db.String(255))
    autre_info = db.Column(db.JSON)
    
    # Relations
    questionnaire = db.relationship('Questionnaire', back_populates='reponses')
    reponses = db.relationship('ReponseQuestion', back_populates='reponse_questionnaire', 
                              cascade='all, delete-orphan', lazy=True)
    
    def __repr__(self):
        return f'<ReponseQuestionnaire #{self.id}>'


class ReponseQuestion(db.Model):
    __tablename__ = 'reponse_question'
    
    id = db.Column(db.Integer, primary_key=True)
    reponse_questionnaire_id = db.Column(db.Integer, db.ForeignKey('reponse_questionnaire.id', ondelete='CASCADE'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    valeur_texte = db.Column(db.Text)
    valeur_numerique = db.Column(db.Float)
    valeur_date = db.Column(db.DateTime)
    fichier_path = db.Column(db.String(500))
    fichier_nom = db.Column(db.String(255))
    fichier_taille = db.Column(db.Integer)
    date_reponse = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Pour les questions à choix multiples
    options_selectionnees = db.relationship('ReponseOption', back_populates='reponse_question',
                                          cascade='all, delete-orphan', lazy=True)
    
    # Relations
    reponse_questionnaire = db.relationship('ReponseQuestionnaire', back_populates='reponses')
    question = db.relationship('Question', back_populates='reponses')
    
    def get_valeur_formatee(self):
        """Retourne la valeur formatée pour l'affichage"""
        if self.valeur_texte:
            return self.valeur_texte
        elif self.valeur_numerique is not None:
            return str(self.valeur_numerique)
        elif self.valeur_date:
            return self.valeur_date.strftime('%d/%m/%Y %H:%M')
        elif self.fichier_path:
            return f"[Fichier] {self.fichier_nom}"
        return ""
    
    def __repr__(self):
        return f'<ReponseQuestion {self.question_id}>'


class ReponseOption(db.Model):
    __tablename__ = 'reponse_option'
    
    id = db.Column(db.Integer, primary_key=True)
    reponse_question_id = db.Column(db.Integer, db.ForeignKey('reponse_question.id', ondelete='CASCADE'), nullable=False)
    option_id = db.Column(db.Integer, db.ForeignKey('option_question.id'), nullable=False)
    texte_autre = db.Column(db.String(500))
    
    # Relations
    reponse_question = db.relationship('ReponseQuestion', back_populates='options_selectionnees')
    option = db.relationship('OptionQuestion')
    
    def __repr__(self):
        return f'<ReponseOption {self.option_id}>'
