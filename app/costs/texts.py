# app/costs/texts.py
"""
Trilingual dictionary for the Costs & Aid Guidance module (ca / es / en).
Terminology aligns with the official Hospital del Mar challenge brief while using
supportive, low-stress phrasing on the patient-facing screen.
"""
from __future__ import annotations

COST_TEXTS: dict[str, dict[str, str]] = {
    # =========================================================================
    # Català (default language, aligned with official challenge terminology)
    # =========================================================================
    'ca': {
        'costs_nav': 'Suport i ajuts',
        'page_title': 'Orientació d’ajuts i planificació',
        'page_subtitle': 'Anticipa els tràmits de suport i registra les cures per a les teves consultes socials.',
        'disease_label': 'Condició de referència',
        'disease_em': 'Esclerosi múltiple (EM)',
        'disease_ela': 'ELA',

        # --- EQ-5D-5L quick check-in ---
        'eq5d_card_title': 'Com et trobes en el dia a dia? (15 s)',
        'eq5d_card_subtitle': 'Escala validada EQ-5D-5L per orientar quan demanar o revisar ajuts.',
        'eq5d_btn_start': 'Actualitzar valoració (15 s)',
        'eq5d_btn_first': 'Fer valoració ràpida (15 s)',
        'eq5d_saved_badge': 'Perfil {profile} · Índex salut: {utility}',
        'eq5d_last_date': 'Última revisió: {date}',

        'dim_mobility': 'Mobilitat (caminar)',
        'dim_self_care': 'Cura personal (rentar-se, vestir-se)',
        'dim_usual_activities': 'Activitats quotidianes (feina, llar, oci)',
        'dim_pain': 'Dolor o malestar',
        'dim_anxiety': 'Ansietat o desànim',

        'lvl_1': '1 · Cap dificultat',
        'lvl_2': '2 · Dificultat lleu',
        'lvl_3': '3 · Dificultat moderada',
        'lvl_4': '4 · Dificultat greu',
        'lvl_5': '5 · Impossibilitat / extrema',

        'severity_none': 'Autonomia plena',
        'severity_mild': 'Impacte lleu',
        'severity_moderate': 'Impacte moderat',
        'severity_severe': 'Necessitat alta de suport',

        # Gentle reassessment prompt
        'reassess_banner_title': 'Bon moment per actualitzar la teva situació',
        'reassess_never_assessed': 'Completa 5 preguntes ràpides per rebre orientació personalitzada sobre ajuts.',
        'reassess_monthly_check': 'Fa més d’un mes de l’última revisió funcional.',
        'reassess_recent_high_fatigue': 'S’han registrat dies recents amb fatiga elevada al diari.',
        'reassess_symptoms_over_24h': 'Has indicat símptomes de més de 24 hores recentment.',

        # --- Aid advisor recommendation cards (rec_title_* & rec_body_*) ---
        'advisor_section_title': 'Orientació personalitzada d’ajuts',
        'advisor_all_good': 'Els teus tràmits estan al dia segons la teva situació actual.',
        'because_prefix': 'Per què t’ho suggerim:',

        'rec_title_apply_ela_fast_track': 'Activar via ràpida d’ELA i suport Grau III+',
        'rec_body_apply_ela_fast_track': 'Contacta amb treball social del teu hospital o CAP per tramitar d’urgència la dependència i les prestacions específiques d’ELA.',

        'rec_title_complete_eq5d_first': 'Personalitza la teva guia d’ajuts en 15 segons',
        'rec_body_complete_eq5d_first': 'Respon les 5 preguntes breus d’autonomia perquè puguem indicar-te quins suports pots sol·licitar amb antelació.',

        'rec_title_apply_disability_certificate': 'Valorar el Certificat de Discapacitat (≥33%)',
        'rec_body_apply_disability_certificate': 'No cal tenir gran limitació motora: amb símptomes crònics o fatiga ja dona accés a beneficis fiscals, adaptació laboral i ajuts PUA.',

        'rec_title_prepare_dependency_early': 'Bon moment per informar-te sobre la Llei de Dependència',
        'rec_body_prepare_dependency_early': 'Tot i tenir dificultats lleus, iniciar la consulta amb treball social del CAP permet anticipar els mesos d’espera administrativa.',

        'rec_title_apply_dependency_now': 'Sol·licitar el reconeixement de Dependència',
        'rec_body_apply_dependency_now': 'El teu nivell actual d’autonomia ja correspon als criteris d’accés a prestacions de cures o serveis d’atenció.',

        'rec_title_request_grade_revision': 'Sol·licitar una Revisió de Grau de dependència',
        'rec_body_request_grade_revision': 'Les teves necessitats de suport han augmentat; pots demanar una actualització de grau per ampliar la cobertura.',

        'rec_title_seek_psychosocial_support': 'Suport emocional i acompanyament social gratuït',
        'rec_body_seek_psychosocial_support': 'Entitats com la Fundació Esclerosi Múltiple (FEM) o la Fundació Miquel Valls ofereixen suport psicològic i assessorament en tràmits.',

        'rec_title_follow_up_overdue_aid': 'Tràmit per sobre del termini legal (180 dies)',
        'rec_body_follow_up_overdue_aid': 'Pots compartir el resum d’aquesta app amb treball social per fer seguiment o reclamació administrativa.',

        'rec_title_waiting_over_pla_cura_target': 'En espera de resolució (>60 dies)',
        'rec_body_waiting_over_pla_cura_target': 'Continua anotant les despeses i cures per deixar constància del període d’espera.',

        # --- Interpretable reason codes (because) ---
        'reason_disease_ela_rapid_progression': 'L’ELA requereix tramitació preferent sense llista d’espera ordinària',
        'reason_ela_grau_iii_plus_support': 'Accés a la protecció estatal i el complement català per a Grau III+ (Decret llei 1/2026)',
        'reason_eq5d_needed_for_personalized_advice': 'Encara no hi ha cap registre funcional EQ-5D desat',
        'reason_eq5d_severity_mild': 'Presència d’impacte funcional lleu en el dia a dia',
        'reason_eq5d_severity_moderate': 'Impacte funcional moderat detectat a l’escala EQ-5D',
        'reason_eq5d_severity_severe': 'Necessitat elevada de suport en les activitats diàries',
        'reason_frequent_high_fatigue_in_log': 'Fatiga freqüent (≥6/10) registrada als últims dies',
        'reason_disability_33_early_benefits': 'Permet deduccions fiscals, protecció laboral i ajuts per a transport o material',
        'reason_adl_limitation_level_3': 'Dificultat moderada en mobilitat o cura personal',
        'reason_adl_limitation_level_4': 'Dificultat greu en mobilitat o cura personal',
        'reason_adl_limitation_level_5': 'Necessitat d’ajuda contínua per a mobilitat o cura personal',
        'reason_catalonia_avg_wait_261_days': 'L’espera mitjana a Catalunya és de 261 dies: tramitar-ho aviat redueix la despesa familiar',
        'reason_mild_mobility_or_selfcare_difficulty': 'Primers senyals d’esforç en mobilitat o cura personal',
        'reason_anticipate_261_days_waiting_time': 'Anticipar la sol·licitud evita mesos sense cobertura pels 261 dies d’espera mitjana',
        'reason_eq5d_worsened_clinically': 'Empitjorament clínicament rellevant respecte a la valoració anterior',
        'reason_severe_functional_limitation': 'Limitació greu en l’autonomia diària',
        'reason_worsened_mobility': 'Més dificultat en mobilitat',
        'reason_worsened_self_care': 'Més dificultat en la cura personal',
        'reason_worsened_usual_activities': 'Més dificultat en les activitats quotidianes',
        'reason_worsened_pain': 'Augment del dolor o malestar',
        'reason_worsened_anxiety': 'Augment de l’ansietat o el desànim',
        'reason_eq5d_anxiety_or_depression_moderate_plus': 'Malestar emocional moderat o alt indicat al qüestionari',
        'reason_exceeded_180_days_legal_limit': 'S’ha superat el termini màxim legal de 180 dies de resolució',
        'reason_can_export_report_for_social_worker': 'Pots aportar el registre objectiu de despeses i espera a la consulta',
        'reason_exceeded_60_days_pla_cura_goal': 'Supera l’objectiu de 60 dies del Pla Cura de Catalunya',

        # --- Planning reference tiles (Benchmark) ---
        'plan_card_title': 'Referència orientativa de recursos i suports',
        'plan_public_aid_label': 'Suport públic mensual estimat ({tier})',
        'plan_benchmark_label': 'Despesa mitjana de referència en aquesta fase',
        'plan_source_note': 'Font orientativa: {source} · No substitueix la valoració social oficial.',
        'plan_explain_toggle': 'Com s’estimen aquestes xifres?',
        'plan_explain_tier_eq5d': 'Nivell assignat: segons el teu últim EQ-5D-5L ({severity}, índex {utility}), s’orienta cap a {tier}.',
        'plan_explain_tier_default': 'Nivell assignat: s’usa la referència inicial d’impacte lleu ({tier}) fins que completis el qüestionari EQ-5D (15 s).',
        'plan_explain_aid_saad': 'Forquilla d’ajut públic (SAAD 2026): el mínim correspon a la prestació per cures familiars (PECEF) i el màxim a la prestació vinculada a servei professional (PEVS).',
        'plan_explain_aid_33': 'Suport públic: valoració mensual orientativa de deduccions fiscals (≥33% discapacitat), descomptes de mobilitat i convocatòries PUA.',
        'plan_explain_aid_ela3': 'Suport públic: prestació estatal Llei ELA (fins a 9.859 €/mes) més el complement català per a Grau III+ fins a 14.788,50 €/mes (Decret llei 1/2026).',
        'plan_explain_bench': 'Pressupost de referència (~{monthly} €/mes ≈ {annual} €/any ÷ 12): mitjana de fisioteràpia, transport, adaptacions i cures familiars assumides segons {source}.',
        'tier_disability_33': 'Certificat ≥33% i ajuts PUA',
        'tier_grado_i': 'Dependència Grau I',
        'tier_grado_i_ii': 'Dependència Grau I–II',
        'tier_grado_ii': 'Dependència Grau II',
        'tier_grado_iii': 'Dependència Grau III',
        'tier_grado_iii_plus': 'Dependència Grau III+ (Llei ELA + Catalunya)',
        'source_sen_consenso_em': 'Consens EM (SEN / Ministeri de Sanitat)',
        'source_fundacion_luzon_2026': 'Informe Fundació Luzón 2026 i Decret llei 1/2026',

        # --- Aid application tracker (Aids) ---
        'aids_section_title': 'Seguiment de sol·licituds d’ajuts',
        'aids_empty': 'Encara no has registrat cap sol·licitud d’ajut.',
        'aids_btn_add': 'Registrar sol·licitud',
        'aid_type_disability': 'Certificat de discapacitat',
        'aid_type_dependency': 'Llei de dependència',
        'aid_type_other': 'Altres ajuts (PUA, adaptació...)',
        'status_pending': 'En espera',
        'status_granted': 'Resolt / Concedit',
        'status_denied': 'Denegat',
        'days_waited_badge': '{days} dies d’espera',
        'milestone_within_pla_cura': 'Dins l’objectiu Pla Cura (≤60 d)',
        'milestone_over_pla_cura': 'Supera objectiu 60 d (límit legal: 180 d)',
        'milestone_over_legal_limit': 'Supera el límit legal de 180 dies',
        'milestone_over_cat_average': 'Supera la mitjana catalana (261 dies)',
        'aid_field_type': 'Tipus d’ajut',
        'aid_field_name': 'Detall (p. ex. Grau I)',
        'aid_field_applied': 'Data de sol·licitud (AAAA-MM-DD)',
        'aid_field_resolved': 'Data de resolució (opcional)',
        'aid_field_amount': 'Import mensual concedit (€, opcional)',
        'aid_btn_mark_granted': 'Marcar com a resolt avui',

        # --- Care & health expense log (Expenses) ---
        'exp_section_title': 'Registre de cures i despeses de salut',
        'exp_section_subtitle': 'Útil per justificar necessitats davant treball social i deduccions fiscals.',
        'exp_btn_add': 'Afegir apunt',
        'exp_btn_view_all': 'Veure tot l’historial ({count})',
        'exp_empty': 'Sense apunts registrats. Pots anotar despeses o hores de cura familiar.',
        'cat_therapy': 'Fisioteràpia i rehabilitació',
        'cat_transport': 'Desplaçaments a consultes',
        'cat_adaptation': 'Adaptacions i material',
        'cat_care': 'Cures informals (hores de família)',
        'cat_other': 'Altres despeses relacionades',
        'exp_field_category': 'Categoria',
        'exp_field_date': 'Data (AAAA-MM-DD)',
        'exp_field_amount': 'Import pagat (€)',
        'exp_field_hours': 'Hores d’ajuda familiar (h)',
        'exp_field_desc': 'Nota breu (opcional)',
        'exp_care_rate_hint': 'Les hores familiars es valoren a {rate} €/h (SMI llar RD 126/2026).',
        'exp_chart_weight_note': 'Les proporcions combinen despeses directes i hores de cura familiar ponderades a {rate} €/h (SMI RD 126/2026).',

        'hist_title': 'Historial de cures i despeses',
        'hist_back': 'Tornar',
        'hist_from': 'Des de (AAAA-MM-DD)',
        'hist_to': 'Fins a (AAAA-MM-DD)',
        'hist_btn_search': 'Cercar',
        'hist_btn_clear': 'Netejar',
        'hist_cat_all': 'Totes',
        'hist_count': '{count} registres trobats',
        'hist_no_match': 'Cap registre coincideix amb el filtre seleccionat.',

        # --- Collapsible bottom section: social work & hidden-cost summary ---
        'report_toggle_title': 'Informe per a treball social i recerca (Cost ocult)',
        'report_toggle_subtitle': 'Resum tècnic del temps d’espera i l’esforç assumit per la família.',
        'report_consent_warning': 'Activa el permís superior (o a Configuració) per copiar i compartir l’informe amb professionals.',
        'report_consent_switch': 'Autoritzo generar el resum per al meu equip clínic / treball social',
        'report_research_switch': 'Comparteixo de forma pseudonimitzada les mètriques d’espera per a recerca en polítiques públiques',
        'report_wait_Cost_label': 'Cost assumit durant l’espera ({days} dies)',
        'report_direct_vs_care': 'Despesa directa: {direct} € · Cures familiars ({hours} h × {rate} €/h): {care} €',
        'report_basis_recorded': 'Base del càlcul: el teu ritme mensual registrat (~{monthly} €/mes ÷ 30,44 dies).',
        'report_basis_benchmark': 'Base del càlcul: referència de la fase actual (~{monthly} €/mes ÷ 30,44 dies, sense apunts propis encara).',
        'report_benchmark_ref_note': 'Referència clínica en aquesta fase ({source}): ~{bench_monthly} €/mes (~{bench_261d} € en 261 dies d’espera).',
        'report_policy_comparison': 'Estimació a Catalunya: esperar 261 dies suposa ~{avg_eur} €, enfront de ~{goal_eur} € si es compleix el Pla Cura (60 dies) — estalvi familiar de {saved_eur} €.',
        'report_btn_copy': 'Copiar resum per a consulta',
        'report_copied_toast': 'Resum copiat al porta-retalls',
        'btn_save': 'Desar',
        'btn_cancel': 'Cancel·lar',
        'btn_delete': 'Eliminar',
    },

    # =========================================================================
    # Español
    # =========================================================================
    'es': {
        'costs_nav': 'Apoyos y ayudas',
        'page_title': 'Orientación de ayudas y planificación',
        'page_subtitle': 'Anticipa trámites de apoyo y registra cuidados para tus consultas con trabajo social.',
        'disease_label': 'Condición de referencia',
        'disease_em': 'Esclerosis múltiple (EM)',
        'disease_ela': 'ELA',

        'eq5d_card_title': '¿Cómo te encuentras en tu día a día? (15 s)',
        'eq5d_card_subtitle': 'Escala validada EQ-5D-5L para orientar cuándo pedir o revisar ayudas.',
        'eq5d_btn_start': 'Actualizar valoración (15 s)',
        'eq5d_btn_first': 'Hacer valoración rápida (15 s)',
        'eq5d_saved_badge': 'Perfil {profile} · Índice salud: {utility}',
        'eq5d_last_date': 'Última revisión: {date}',

        'dim_mobility': 'Movilidad (caminar)',
        'dim_self_care': 'Cuidado personal (lavarse, vestirse)',
        'dim_usual_activities': 'Actividades cotidianas (trabajo, hogar, ocio)',
        'dim_pain': 'Dolor o malestar',
        'dim_anxiety': 'Ansiedad o desánimo',

        'lvl_1': '1 · Sin dificultad',
        'lvl_2': '2 · Dificultad leve',
        'lvl_3': '3 · Dificultad moderada',
        'lvl_4': '4 · Dificultad grave',
        'lvl_5': '5 · Imposibilidad / extrema',

        'severity_none': 'Autonomía plena',
        'severity_mild': 'Impacto leve',
        'severity_moderate': 'Impacto moderado',
        'severity_severe': 'Alta necesidad de apoyo',

        'reassess_banner_title': 'Buen momento para actualizar tu situación',
        'reassess_never_assessed': 'Completa 5 preguntas rápidas para recibir orientación personalizada sobre ayudas.',
        'reassess_monthly_check': 'Ha pasado más de un mes desde tu última revisión funcional.',
        'reassess_recent_high_fatigue': 'Se han registrado días recientes con fatiga elevada en el diario.',
        'reassess_symptoms_over_24h': 'Has indicado síntomas de más de 24 horas recientemente.',

        'advisor_section_title': 'Orientación personalizada de ayudas',
        'advisor_all_good': 'Tus trámites están al día según tu situación actual.',
        'because_prefix': 'Por qué te lo sugerimos:',

        'rec_title_apply_ela_fast_track': 'Activar vía rápida de ELA y apoyo Grado III+',
        'rec_body_apply_ela_fast_track': 'Contacta con trabajo social de tu hospital o CAP para tramitar de urgencia la dependencia y las prestaciones específicas de ELA.',

        'rec_title_complete_eq5d_first': 'Personaliza tu guía de ayudas en 15 segundos',
        'rec_body_complete_eq5d_first': 'Responde las 5 preguntas breves de autonomía para indicarte qué apoyos puedes solicitar con antelación.',

        'rec_title_apply_disability_certificate': 'Valorar el Certificado de Discapacidad (≥33%)',
        'rec_body_apply_disability_certificate': 'No requiere gran limitación motora: con síntomas crónicos o fatiga ya facilita beneficios fiscales, adaptación laboral y ayudas PUA.',

        'rec_title_prepare_dependency_early': 'Buen momento para informarte sobre la Ley de Dependencia',
        'rec_body_prepare_dependency_early': 'Aunque tengas dificultades leves, consultar ya con trabajo social del CAP permite anticipar los meses de espera administrativa.',

        'rec_title_apply_dependency_now': 'Solicitar el reconocimiento de Dependencia',
        'rec_body_apply_dependency_now': 'Tu nivel actual de autonomía ya encaja con los criterios de acceso a prestaciones de cuidados o servicios.',

        'rec_title_request_grade_revision': 'Solicitar una Revisión de Grado de dependencia',
        'rec_body_request_grade_revision': 'Tus necesidades de apoyo han aumentado; puedes pedir una actualización de grado para ampliar la cobertura.',

        'rec_title_seek_psychosocial_support': 'Apoyo emocional y acompañamiento social gratuito',
        'rec_body_seek_psychosocial_support': 'Entidades como la Fundació Esclerosi Múltiple (FEM) o la Fundació Miquel Valls ofrecen apoyo psicológico y ayuda con trámites.',

        'rec_title_follow_up_overdue_aid': 'Trámite por encima del plazo legal (180 días)',
        'rec_body_follow_up_overdue_aid': 'Puedes compartir el resumen de esta app con trabajo social para hacer seguimiento o reclamación.',

        'rec_title_waiting_over_pla_cura_target': 'En espera de resolución (>60 días)',
        'rec_body_waiting_over_pla_cura_target': 'Sigue anotando gastos y cuidados para dejar constancia del periodo de espera.',

        'reason_disease_ela_rapid_progression': 'La ELA requiere tramitación preferente sin lista de espera ordinaria',
        'reason_ela_grau_iii_plus_support': 'Acceso a la protección estatal y al complemento catalán para Grado III+ (Decret llei 1/2026)',
        'reason_eq5d_needed_for_personalized_advice': 'Aún no hay ningún registro funcional EQ-5D guardado',
        'reason_eq5d_severity_mild': 'Presencia de impacto funcional leve en el día a día',
        'reason_eq5d_severity_moderate': 'Impacto funcional moderado detectado en la escala EQ-5D',
        'reason_eq5d_severity_severe': 'Necesidad elevada de apoyo en las actividades diarias',
        'reason_frequent_high_fatigue_in_log': 'Fatiga frecuente (≥6/10) registrada en los últimos días',
        'reason_disability_33_early_benefits': 'Permite deducciones fiscales, protección laboral y ayudas para transporte o material',
        'reason_adl_limitation_level_3': 'Dificultad moderada en movilidad o cuidado personal',
        'reason_adl_limitation_level_4': 'Dificultad grave en movilidad o cuidado personal',
        'reason_adl_limitation_level_5': 'Necesidad de ayuda continua para movilidad o cuidado personal',
        'reason_catalonia_avg_wait_261_days': 'La espera media en Cataluña es de 261 días: tramitarlo pronto reduce el gasto familiar',
        'reason_mild_mobility_or_selfcare_difficulty': 'Primeras señales de esfuerzo en movilidad o cuidado personal',
        'reason_anticipate_261_days_waiting_time': 'Anticipar la solicitud evita meses sin cobertura ante los 261 días de espera media',
        'reason_eq5d_worsened_clinically': 'Empeoramiento clínicamente relevante respecto a la valoración anterior',
        'reason_severe_functional_limitation': 'Limitación grave en la autonomía diaria',
        'reason_worsened_mobility': 'Mayor dificultad en movilidad',
        'reason_worsened_self_care': 'Mayor dificultad en el cuidado personal',
        'reason_worsened_usual_activities': 'Mayor dificultad en las actividades cotidianas',
        'reason_worsened_pain': 'Aumento del dolor o malestar',
        'reason_worsened_anxiety': 'Aumento de la ansiedad o el desánimo',
        'reason_eq5d_anxiety_or_depression_moderate_plus': 'Malestar emocional moderado o alto indicado en el cuestionario',
        'reason_exceeded_180_days_legal_limit': 'Se ha superado el plazo máximo legal de 180 días de resolución',
        'reason_can_export_report_for_social_worker': 'Puedes aportar el registro objetivo de gastos y espera en la consulta',
        'reason_exceeded_60_days_pla_cura_goal': 'Supera el objetivo de 60 días del Pla Cura de Cataluña',

        'plan_card_title': 'Referencia orientativa de recursos y apoyos',
        'plan_public_aid_label': 'Apoyo público mensual estimado ({tier})',
        'plan_benchmark_label': 'Gasto medio de referencia en esta etapa',
        'plan_source_note': 'Fuente orientativa: {source} · No sustituye la valoración social oficial.',
        'plan_explain_toggle': '¿Cómo se estiman estas cifras?',
        'plan_explain_tier_eq5d': 'Nivel asignado: según tu último EQ-5D-5L ({severity}, índice {utility}), se orienta hacia {tier}.',
        'plan_explain_tier_default': 'Nivel asignado: se usa la referencia inicial de impacto leve ({tier}) hasta que completes el cuestionario EQ-5D (15 s).',
        'plan_explain_aid_saad': 'Horquilla de ayuda pública (SAAD 2026): el mínimo corresponde a cuidados en el entorno familiar (PECEF) y el máximo a prestación vinculada a servicio profesional (PEVS).',
        'plan_explain_aid_33': 'Apoyo público: estimación mensual orientativa de deducciones fiscales (≥33% discapacidad), transporte y ayudas PUA.',
        'plan_explain_aid_ela3': 'Apoyo público: prestación estatal Ley ELA (hasta 9.859 €/mes) más el complemento catalán para Grado III+ hasta 14.788,50 €/mes (Decret llei 1/2026).',
        'plan_explain_bench': 'Presupuesto de referencia (~{monthly} €/mes ≈ {annual} €/año ÷ 12): media de fisioterapia, transporte, adaptaciones y cuidados familiares según {source}.',
        'tier_disability_33': 'Certificado ≥33% y ayudas PUA',
        'tier_grado_i': 'Dependencia Grado I',
        'tier_grado_i_ii': 'Dependencia Grado I–II',
        'tier_grado_ii': 'Dependencia Grado II',
        'tier_grado_iii': 'Dependencia Grado III',
        'tier_grado_iii_plus': 'Dependencia Grado III+ (Ley ELA + Cataluña)',
        'source_sen_consenso_em': 'Consenso EM (SEN / Ministerio de Sanidad)',
        'source_fundacion_luzon_2026': 'Informe Fundación Luzón 2026 y Decret llei 1/2026',

        'aids_section_title': 'Seguimiento de solicitudes de ayudas',
        'aids_empty': 'Aún no has registrado ninguna solicitud de ayuda.',
        'aids_btn_add': 'Registrar solicitud',
        'aid_type_disability': 'Certificado de discapacidad',
        'aid_type_dependency': 'Ley de dependencia',
        'aid_type_other': 'Otras ayudas (PUA, adaptación...)',
        'status_pending': 'En espera',
        'status_granted': 'Resuelto / Concedido',
        'status_denied': 'Denegado',
        'days_waited_badge': '{days} días de espera',
        'milestone_within_pla_cura': 'Dentro del objetivo Pla Cura (≤60 d)',
        'milestone_over_pla_cura': 'Supera objetivo 60 d (límite legal: 180 d)',
        'milestone_over_legal_limit': 'Supera el límite legal de 180 días',
        'milestone_over_cat_average': 'Supera la media catalana (261 días)',
        'aid_field_type': 'Tipo de ayuda',
        'aid_field_name': 'Detalle (p. ej. Grado I)',
        'aid_field_applied': 'Fecha de solicitud (AAAA-MM-DD)',
        'aid_field_resolved': 'Fecha de resolución (opcional)',
        'aid_field_amount': 'Importe mensual concedido (€, opcional)',
        'aid_btn_mark_granted': 'Marcar como resuelto hoy',

        'exp_section_title': 'Registro de cuidados y gastos de salud',
        'exp_section_subtitle': 'Útil para justificar necesidades ante trabajo social y deducciones fiscales.',
        'exp_btn_add': 'Añadir apunte',
        'exp_btn_view_all': 'Ver todo el historial ({count})',
        'exp_empty': 'Sin apuntes registrados. Puedes anotar gastos u horas de cuidado familiar.',
        'cat_therapy': 'Fisioterapia y rehabilitación',
        'cat_transport': 'Desplazamientos a consultas',
        'cat_adaptation': 'Adaptaciones y material',
        'cat_care': 'Cuidados informales (horas familiares)',
        'cat_other': 'Otros gastos relacionados',
        'exp_field_category': 'Categoría',
        'exp_field_date': 'Fecha (AAAA-MM-DD)',
        'exp_field_amount': 'Importe pagado (€)',
        'exp_field_hours': 'Horas de ayuda familiar (h)',
        'exp_field_desc': 'Nota breve (opcional)',
        'exp_care_rate_hint': 'Las horas familiares se valoran a {rate} €/h (SMI hogar RD 126/2026).',
        'exp_chart_weight_note': 'Las proporciones combinan gastos directos y horas de cuidado familiar ponderadas a {rate} €/h (SMI RD 126/2026).',

        'hist_title': 'Historial de cuidados y gastos',
        'hist_back': 'Volver',
        'hist_from': 'Desde (AAAA-MM-DD)',
        'hist_to': 'Hasta (AAAA-MM-DD)',
        'hist_btn_search': 'Buscar',
        'hist_btn_clear': 'Limpiar',
        'hist_cat_all': 'Todas',
        'hist_count': '{count} registros encontrados',
        'hist_no_match': 'Ningún registro coincide con el filtro seleccionado.',

        'report_toggle_title': 'Informe para trabajo social e investigación (Coste oculto)',
        'report_toggle_subtitle': 'Resumen técnico del tiempo de espera y el esfuerzo asumido por la familia.',
        'report_consent_warning': 'Activa el permiso superior (o en Ajustes) para copiar y compartir el informe con profesionales.',
        'report_consent_switch': 'Autorizo generar el resumen para mi equipo clínico / trabajo social',
        'report_research_switch': 'Comparto de forma seudonimizada las métricas de espera para investigación en políticas públicas',
        'report_wait_Cost_label': 'Coste asumido durante la espera ({days} días)',
        'report_direct_vs_care': 'Gasto directo: {direct} € · Cuidados familiares ({hours} h × {rate} €/h): {care} €',
        'report_basis_recorded': 'Base del cálculo: tu ritmo mensual registrado (~{monthly} €/mes ÷ 30,44 días).',
        'report_basis_benchmark': 'Base del cálculo: referencia de la etapa actual (~{monthly} €/mes ÷ 30,44 días, aún sin apuntes propios).',
        'report_benchmark_ref_note': 'Referencia clínica en esta etapa ({source}): ~{bench_monthly} €/mes (~{bench_261d} € en 261 días de espera).',
        'report_policy_comparison': 'Estimación en Cataluña: esperar 261 días supone ~{avg_eur} €, frente a ~{goal_eur} € si se cumple el Pla Cura (60 días) — ahorro familiar de {saved_eur} €.',
        'report_btn_copy': 'Copiar resumen para consulta',
        'report_copied_toast': 'Resumen copiado al portapapeles',
        'btn_save': 'Guardar',
        'btn_cancel': 'Cancelar',
        'btn_delete': 'Eliminar',
    },

    # =========================================================================
    # English
    # =========================================================================
    'en': {
        'costs_nav': 'Support & aids',
        'page_title': 'Aid guidance & planning',
        'page_subtitle': 'Anticipate public support applications and log care needs for social work consultations.',
        'disease_label': 'Reference condition',
        'disease_em': 'Multiple Sclerosis (MS)',
        'disease_ela': 'ALS (ELA)',

        'eq5d_card_title': 'How are you managing day to day? (15 s)',
        'eq5d_card_subtitle': 'Validated EQ-5D-5L check-in to guide when to apply for or review support.',
        'eq5d_btn_start': 'Update check-in (15 s)',
        'eq5d_btn_first': 'Start quick check-in (15 s)',
        'eq5d_saved_badge': 'Profile {profile} · Health index: {utility}',
        'eq5d_last_date': 'Last check-in: {date}',

        'dim_mobility': 'Mobility (walking)',
        'dim_self_care': 'Self-care (washing, dressing)',
        'dim_usual_activities': 'Usual activities (work, home, leisure)',
        'dim_pain': 'Pain or discomfort',
        'dim_anxiety': 'Anxiety or low mood',

        'lvl_1': '1 · No problems',
        'lvl_2': '2 · Slight problems',
        'lvl_3': '3 · Moderate problems',
        'lvl_4': '4 · Severe problems',
        'lvl_5': '5 · Unable / extreme',

        'severity_none': 'Full autonomy',
        'severity_mild': 'Mild impact',
        'severity_moderate': 'Moderate impact',
        'severity_severe': 'High support need',

        'reassess_banner_title': 'Good time to refresh your check-in',
        'reassess_never_assessed': 'Answer 5 quick questions to get tailored guidance on public support.',
        'reassess_monthly_check': 'Over a month has passed since your last functional check-in.',
        'reassess_recent_high_fatigue': 'Recent high-fatigue days were recorded in your daily log.',
        'reassess_symptoms_over_24h': 'You recently reported symptoms lasting over 24 hours.',

        'advisor_section_title': 'Personalized support guidance',
        'advisor_all_good': 'Your support applications are up to date for your current status.',
        'because_prefix': 'Why we suggest this:',

        'rec_title_apply_ela_fast_track': 'Activate ALS fast-track & Grade III+ support',
        'rec_body_apply_ela_fast_track': 'Contact your hospital or primary care social worker to fast-track dependency and ALS-specific benefits.',

        'rec_title_complete_eq5d_first': 'Personalize your support guide in 15 seconds',
        'rec_body_complete_eq5d_first': 'Complete the 5 short autonomy questions so we can flag which benefits you can apply for early.',

        'rec_title_apply_disability_certificate': 'Consider the Disability Certificate (≥33%)',
        'rec_body_apply_disability_certificate': 'Severe mobility loss is not required: chronic symptoms or fatigue can qualify for tax relief, workplace protection and PUA grants.',

        'rec_title_prepare_dependency_early': 'Good time to inquire about Dependency Law support',
        'rec_body_prepare_dependency_early': 'Even with mild difficulties, speaking with your local social worker now helps offset long administrative waiting times.',

        'rec_title_apply_dependency_now': 'Apply for Dependency Law recognition',
        'rec_body_apply_dependency_now': 'Your current autonomy level aligns with eligibility criteria for care allowances or home support services.',

        'rec_title_request_grade_revision': 'Request a Dependency Grade Revision',
        'rec_body_request_grade_revision': 'Your support needs have increased; you can request a grade review to expand your care coverage.',

        'rec_title_seek_psychosocial_support': 'Free emotional & social work support available',
        'rec_body_seek_psychosocial_support': 'Patient groups like FEM or Fundació Miquel Valls offer free psychological support and help with paperwork.',

        'rec_title_follow_up_overdue_aid': 'Application past the 180-day legal limit',
        'rec_body_follow_up_overdue_aid': 'You can share the summary below with your social worker to follow up on your pending file.',

        'rec_title_waiting_over_pla_cura_target': 'Awaiting resolution (>60 days)',
        'rec_body_waiting_over_pla_cura_target': 'Keep logging care hours and expenses to document the waiting period.',

        'reason_disease_ela_rapid_progression': 'ALS requires priority fast-track processing without standard waiting lists',
        'reason_ela_grau_iii_plus_support': 'Access to national protection plus Catalonia’s Grade III+ supplement (Decree-Law 1/2026)',
        'reason_eq5d_needed_for_personalized_advice': 'No EQ-5D functional check-in saved yet',
        'reason_eq5d_severity_mild': 'Mild functional impact in daily life',
        'reason_eq5d_severity_moderate': 'Moderate functional impact on the EQ-5D scale',
        'reason_eq5d_severity_severe': 'High daily support needs reported',
        'reason_frequent_high_fatigue_in_log': 'Frequent high fatigue (≥6/10) logged in recent days',
        'reason_disability_33_early_benefits': 'Unlocks tax deductions, workplace accommodations, and mobility/equipment grants',
        'reason_adl_limitation_level_3': 'Moderate difficulty with mobility or self-care',
        'reason_adl_limitation_level_4': 'Severe difficulty with mobility or self-care',
        'reason_adl_limitation_level_5': 'Continuous assistance needed for mobility or self-care',
        'reason_catalonia_avg_wait_261_days': 'Average wait in Catalonia is 261 days: applying early reduces out-of-pocket burden',
        'reason_mild_mobility_or_selfcare_difficulty': 'Early signs of extra effort in mobility or self-care',
        'reason_anticipate_261_days_waiting_time': 'Applying ahead of time avoids uncovered months given the 261-day average wait',
        'reason_eq5d_worsened_clinically': 'Clinically meaningful decline compared to your previous check-in',
        'reason_severe_functional_limitation': 'Severe limitation in daily autonomy',
        'reason_worsened_mobility': 'Increased difficulty in mobility',
        'reason_worsened_self_care': 'Increased difficulty in self-care',
        'reason_worsened_usual_activities': 'Increased difficulty in usual activities',
        'reason_worsened_pain': 'Increased pain or discomfort',
        'reason_worsened_anxiety': 'Increased anxiety or low mood',
        'reason_eq5d_anxiety_or_depression_moderate_plus': 'Moderate or high emotional distress reported',
        'reason_exceeded_180_days_legal_limit': 'Exceeded the statutory 180-day maximum resolution period',
        'reason_can_export_report_for_social_worker': 'Objective waiting and expense records can support your consultation',
        'reason_exceeded_60_days_pla_cura_goal': 'Exceeds Catalonia’s 60-day Pla Cura target',

        'plan_card_title': 'Orientative support & planning reference',
        'plan_public_aid_label': 'Estimated monthly public support ({tier})',
        'plan_benchmark_label': 'Reference monthly care budget at this stage',
        'plan_source_note': 'Reference source: {source} · Does not replace official social assessment.',
        'plan_explain_toggle': 'How are these figures estimated?',
        'plan_explain_tier_eq5d': 'Assigned tier: based on your latest EQ-5D-5L check-in ({severity}, index {utility}), mapped to {tier}.',
        'plan_explain_tier_default': 'Assigned tier: using the default mild-impact baseline ({tier}) until you complete the 15 s EQ-5D check-in.',
        'plan_explain_aid_saad': 'Public support range (SAAD 2026): lower bound = family caregiver allowance (PECEF); upper bound = linked professional care service allowance (PEVS).',
        'plan_explain_aid_33': 'Public support: orientative monthly value of ≥33% Disability Certificate tax relief, mobility discounts, and PUA equipment grants.',
        'plan_explain_aid_ela3': 'Public support: State ALS Law benefit (up to 9,859 €/mo) plus Catalonia’s Grade III+ supplement up to 14,788.50 €/mo (Decree-Law 1/2026).',
        'plan_explain_bench': 'Reference budget (~{monthly} €/mo ≈ {annual} €/yr ÷ 12): average family-assumed rehab, transport, home adaptation, and informal care reported in {source}.',
        'tier_disability_33': '≥33% Certificate & PUA grants',
        'tier_grado_i': 'Dependency Grade I',
        'tier_grado_i_ii': 'Dependency Grade I–II',
        'tier_grado_ii': 'Dependency Grade II',
        'tier_grado_iii': 'Dependency Grade III',
        'tier_grado_iii_plus': 'Dependency Grade III+ (ALS Law + Catalonia)',
        'source_sen_consenso_em': 'MS Consensus (SEN / Ministry of Health)',
        'source_fundacion_luzon_2026': 'Fundación Luzón 2026 Report & Decree-Law 1/2026',

        'aids_section_title': 'Aid application tracker',
        'aids_empty': 'No aid applications logged yet.',
        'aids_btn_add': 'Log application',
        'aid_type_disability': 'Disability certificate',
        'aid_type_dependency': 'Dependency Law',
        'aid_type_other': 'Other grants (PUA, home adaptation...)',
        'status_pending': 'Pending',
        'status_granted': 'Resolved / Granted',
        'status_denied': 'Denied',
        'days_waited_badge': '{days} days waiting',
        'milestone_within_pla_cura': 'Within Pla Cura target (≤60 d)',
        'milestone_over_pla_cura': 'Past 60 d target (legal limit: 180 d)',
        'milestone_over_legal_limit': 'Past 180-day statutory limit',
        'milestone_over_cat_average': 'Past Catalonia average (261 days)',
        'aid_field_type': 'Aid type',
        'aid_field_name': 'Detail (e.g. Grade I)',
        'aid_field_applied': 'Application date (YYYY-MM-DD)',
        'aid_field_resolved': 'Resolution date (optional)',
        'aid_field_amount': 'Monthly granted amount (€, optional)',
        'aid_btn_mark_granted': 'Mark resolved today',

        'exp_section_title': 'Care & health expense log',
        'exp_section_subtitle': 'Helpful for documenting support needs for social workers and tax deductions.',
        'exp_btn_add': 'Add entry',
        'exp_btn_view_all': 'View all entries ({count})',
        'exp_empty': 'No entries yet. You can log direct expenses or family care hours.',
        'cat_therapy': 'Physiotherapy & rehab',
        'cat_transport': 'Medical transport',
        'cat_adaptation': 'Home adaptation & equipment',
        'cat_care': 'Informal family care (hours)',
        'cat_other': 'Other related expenses',
        'exp_field_category': 'Category',
        'exp_field_date': 'Date (YYYY-MM-DD)',
        'exp_field_amount': 'Amount paid (€)',
        'exp_field_hours': 'Family care hours (h)',
        'exp_field_desc': 'Short note (optional)',
        'exp_care_rate_hint': 'Family care hours are valued at {rate} €/h (RD 126/2026 minimum wage).',
        'exp_chart_weight_note': 'Proportions combine direct expenses and family care hours weighted at {rate} €/h (SMI RD 126/2026).',

        'hist_title': 'Care & expense history',
        'hist_back': 'Back',
        'hist_from': 'From (YYYY-MM-DD)',
        'hist_to': 'To (YYYY-MM-DD)',
        'hist_btn_search': 'Filter',
        'hist_btn_clear': 'Reset',
        'hist_cat_all': 'All',
        'hist_count': '{count} entries found',
        'hist_no_match': 'No entries match the selected filter.',

        'report_toggle_title': 'Social work & policy research summary (Hidden cost)',
        'report_toggle_subtitle': 'Technical summary of waiting days and family-assumed effort.',
        'report_consent_warning': 'Enable the permission above (or in Settings) to copy and share the report with professionals.',
        'report_consent_switch': 'Allow generating summary for my clinical / social work team',
        'report_research_switch': 'Share pseudonymized waiting metrics for public policy research',
        'report_wait_Cost_label': 'Assumed cost while waiting ({days} days)',
        'report_direct_vs_care': 'Out-of-pocket: {direct} € · Family care ({hours} h × {rate} €/h): {care} €',
        'report_basis_recorded': 'Calculation basis: your recorded monthly pace (~{monthly} €/mo ÷ 30.44 days).',
        'report_basis_benchmark': 'Calculation basis: current stage reference (~{monthly} €/mo ÷ 30.44 days, no personal entries yet).',
        'report_benchmark_ref_note': 'Clinical stage reference ({source}): ~{bench_monthly} €/mo (~{bench_261d} € over a 261-day wait).',
        'report_policy_comparison': 'Catalonia benchmark: a 261-day wait represents ~{avg_eur} €, vs ~{goal_eur} € under the 60-day Pla Cura target — saving families {saved_eur} €.',
        'report_btn_copy': 'Copy summary for consultation',
        'report_copied_toast': 'Summary copied to clipboard',
        'btn_save': 'Save',
        'btn_cancel': 'Cancel',
        'btn_delete': 'Delete',
    },
}


def ct(key: str, lang: str = 'ca', **kwargs) -> str:
    """Return localized text for `key` (same signature and fallback behavior as app.translations.t)."""
    lang_map = COST_TEXTS.get(lang) or COST_TEXTS['ca']
    template = lang_map.get(key) or COST_TEXTS['en'].get(key) or key
    return template.format(**kwargs) if kwargs else template


def ct_dict(key: str, **kwargs) -> dict[str, str]:
    """Return {'ca': ..., 'es': ..., 'en': ...} mapping for app.data_input widgets."""
    return {lg: ct(key, lg, **kwargs) for lg in ('ca', 'es', 'en')}


def format_social_worker_report(snapshot: dict, lang: str = 'ca') -> str:
    """Format `get_costs_snapshot()` output as a plain-text summary ready to share with social work / clinicians."""
    eq = snapshot.get('eq5d')
    wait = snapshot['waiting_impact']
    disease_label = ct(f"disease_{snapshot['disease_type']}", lang)

    lines = [
        f"=== Demà, millor · {ct('report_toggle_title', lang)} ({snapshot['today']}) ===",
        f"• {ct('disease_label', lang)}: {disease_label}",
    ]
    if eq:
        sev_txt = ct(f"severity_{eq['severity']}", lang)
        lines.append(
            f"• EQ-5D-5L: {eq['profile']} | Utility ES: {eq['utility']} ({sev_txt})"
        )
    rate_val = wait.get('care_hourly_rate', 9.55)
    rate_str = f"{rate_val:.2f}"
    if wait['has_aid_application']:
        direct_str = f"{wait['assumed_direct_eur']:.2f}"
        care_str = f"{wait['assumed_care_eur']:.2f}"
        detail_line = ct(
            'report_direct_vs_care',
            lang,
            direct=direct_str,
            hours=wait['assumed_care_hours'],
            rate=rate_str,
            care=care_str,
        )
        lines.append(
            f"• {ct('report_wait_Cost_label', lang, days=wait['days_waited'])}: "
            f"{wait['assumed_total_eur']:.2f} €"
        )
        lines.append(f"  - {detail_line}")

    basis_key = 'report_basis_benchmark' if wait.get('using_benchmark_fallback', True) else 'report_basis_recorded'
    basis_line = ct(basis_key, lang, monthly=f"{wait['effective_monthly_eur']:.0f}")
    policy_line = ct(
        'report_policy_comparison',
        lang,
        avg_eur=f"{wait['projected_261d_wait_eur']:.0f}",
        goal_eur=f"{wait['projected_60d_pla_cura_eur']:.0f}",
        saved_eur=f"{wait['pla_cura_savings_eur']:.0f}",
    )
    lines.append(f"• {basis_line}")
    lines.append(f"  - {policy_line}")
    bm = snapshot.get('benchmark')
    if not wait.get('using_benchmark_fallback', True) and bm:
        bench_m = bm['benchmark_monthly_eur']
        bench_261d = round((bench_m / 30.44) * 261, 2)
        ref_line = ct(
            'report_benchmark_ref_note',
            lang,
            source=ct(f"source_{bm['source_code']}", lang),
            bench_monthly=f"{bench_m:.0f}",
            bench_261d=f"{bench_261d:.0f}",
        )
        lines.append(f"  - {ref_line}")
    return '\n'.join(lines)