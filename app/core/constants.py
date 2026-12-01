"""Shared application identifiers, demo data, and API field names."""

from typing import Final

FIELD_USERNAME: Final = "username"
FIELD_PASSWORD: Final = "password"
FIELD_GRANT_TYPE: Final = "grant_type"
FIELD_ACCESS_TOKEN: Final = "access_token"
FIELD_TOKEN_TYPE: Final = "token_type"
FIELD_SUBJECT: Final = "sub"
FIELD_DETAIL: Final = "detail"
FIELD_EMAIL: Final = "email"
FIELD_ROLE: Final = "role"
FIELD_USER_KEY: Final = "user_key"
FIELD_USER: Final = "user"
FIELD_CATEGORY: Final = "category"
FIELD_CATEGORY_LABEL: Final = "category_label"
FIELD_CATEGORY_FOCUS: Final = "category_focus"
FIELD_SPREAD: Final = "spread"
FIELD_SPREAD_LABEL: Final = "spread_label"
FIELD_QUESTION: Final = "question"
FIELD_CARDS: Final = "cards"
FIELD_POSITION: Final = "position"
FIELD_POSITION_LABEL: Final = "position_label"
FIELD_NAME: Final = "name"
FIELD_KEYWORDS: Final = "keywords"
FIELD_INTERPRETATION: Final = "interpretation"
FIELD_SESSION_ID: Final = "session_id"
FIELD_SECTION: Final = "section"
FIELD_STARTED_AT: Final = "started_at"
FIELD_SECTION_TRACKING: Final = "section_tracking"
FIELD_ADMIN: Final = "admin"
FIELD_ROWS: Final = "rows"
FIELD_DURATIONS: Final = "durations"
FIELD_LABEL: Final = "label"
FIELD_SECONDS: Final = "seconds"
FIELD_FORMATTED: Final = "formatted"
SPREAD_PAST_PRESENT_FUTURE: Final = "past_present_future"
SPREAD_ADVICE: Final = "advice"
SPREAD_DECISION: Final = "decision"
SPREAD_SITUATION_OBSTACLE_ADVICE: Final = "situation_obstacle_advice"

API_FIELDS: Final = {
    "accessToken": FIELD_ACCESS_TOKEN,
    "cards": FIELD_CARDS,
    "category": FIELD_CATEGORY,
    "categoryFocus": FIELD_CATEGORY_FOCUS,
    "categoryLabel": FIELD_CATEGORY_LABEL,
    "detail": FIELD_DETAIL,
    "interpretation": FIELD_INTERPRETATION,
    "keywords": FIELD_KEYWORDS,
    "name": FIELD_NAME,
    "position": FIELD_POSITION,
    "positionLabel": FIELD_POSITION_LABEL,
    "question": FIELD_QUESTION,
    "section": FIELD_SECTION,
    "sessionId": FIELD_SESSION_ID,
    "spread": FIELD_SPREAD,
    "spreadLabel": FIELD_SPREAD_LABEL,
}

DEMO_USERNAME: Final = "admin"
DEMO_PASSWORD: Final = "admin"
DEMO_DISPLAY_NAME: Final = "Admin"
DEMO_EMAIL: Final = "admin@example.com"
ADMIN_ROLE: Final = "admin"
INVALID_PASSWORD: Final = "incorrect"
INVALID_CATEGORY: Final = "unknown"
GRANT_TYPE_PASSWORD: Final = "password"

CATEGORY_LOVE: Final = "amor"
CATEGORY_WORK: Final = "trabajo"
CATEGORY_GROWTH: Final = "crecimiento"
CATEGORY_GENERAL: Final = "general"
DEFAULT_CATEGORY: Final = CATEGORY_LOVE
CATEGORY_IDS: Final = {
    "love": CATEGORY_LOVE,
    "work": CATEGORY_WORK,
    "growth": CATEGORY_GROWTH,
    "general": CATEGORY_GENERAL,
}

CATEGORY_DESCRIPTIONS: Final = {
    CATEGORY_LOVE: "Vínculos, afecto y conexión",
    CATEGORY_WORK: "Proyectos, rumbo y recursos",
    CATEGORY_GROWTH: "Autoconocimiento y cambios",
    CATEGORY_GENERAL: "Una mirada abierta a tu momento",
}
READING_FLOW_SECTION_LABELS: Final = (
    "Bienvenida",
    "Tu tirada",
    "Tu tema",
    "El encuentro",
    "Tu lectura",
    "Integrar",
)
READING_FLOW_SECTION_COUNT: Final = len(READING_FLOW_SECTION_LABELS)

SPREAD_TEXT: Final = {
    SPREAD_PAST_PRESENT_FUTURE: (
        "Pasado, presente y futuro",
        "Comprende tu camino y las posibilidades que se abren.",
    ),
    SPREAD_ADVICE: (
        "Tirada de consejo",
        "Descubre qué hacer y qué conviene evitar.",
    ),
    SPREAD_DECISION: (
        "Toma de decisiones",
        "Explora tu situación y dos caminos posibles.",
    ),
    SPREAD_SITUATION_OBSTACLE_ADVICE: (
        "Situación, obstáculo y consejo",
        "Mira qué ocurre, qué lo dificulta y qué puede ayudarte.",
    ),
}

POSITION_PAST: Final = "Pasado"
POSITION_PRESENT: Final = "Presente"
POSITION_FUTURE: Final = "Lo que viene"
POSITION_DO: Final = "Lo que debes hacer"
POSITION_AVOID: Final = "Lo que debes evitar"
POSITION_CURRENT_SITUATION: Final = "Situación actual"
POSITION_OPTION_A: Final = "Opción A"
POSITION_OPTION_B: Final = "Opción B"
POSITION_SITUATION: Final = "Situación"
POSITION_OBSTACLE: Final = "Obstáculo"
POSITION_ADVICE: Final = "Consejo"

CARD_FOOL: Final = "El Loco"
CARD_MAGICIAN: Final = "El Mago"
CARD_HIGH_PRIESTESS: Final = "La Sacerdotisa"
CARD_EMPRESS: Final = "La Emperatriz"
CARD_EMPEROR: Final = "El Emperador"
CARD_HIEROPHANT: Final = "El Hierofante"
CARD_LOVERS: Final = "Los Enamorados"
CARD_CHARIOT: Final = "El Carro"
CARD_STRENGTH: Final = "La Fuerza"
CARD_HERMIT: Final = "El Ermitaño"
CARD_WHEEL_OF_FORTUNE: Final = "La Rueda de la Fortuna"
CARD_JUSTICE: Final = "La Justicia"
CARD_HANGED_MAN: Final = "El Colgado"
CARD_DEATH: Final = "La Muerte"
CARD_TEMPERANCE: Final = "La Templanza"
CARD_DEVIL: Final = "El Diablo"
CARD_TOWER: Final = "La Torre"
CARD_STAR: Final = "La Estrella"
CARD_MOON: Final = "La Luna"
CARD_SUN: Final = "El Sol"
CARD_JUDGMENT: Final = "El Juicio"
CARD_WORLD: Final = "El Mundo"

SAMPLE_QUESTION: Final = "¿Cómo puedo escuchar mejor?"
GENERAL_QUESTION: Final = "¿Qué necesito tener en cuenta?"
SAMPLE_ANALYTICS_USERNAME: Final = "Ana"

SAMPLE_CARDS = (
    {FIELD_POSITION: POSITION_PAST, FIELD_NAME: CARD_FOOL},
    {FIELD_POSITION: POSITION_PRESENT, FIELD_NAME: CARD_MAGICIAN},
    {FIELD_POSITION: POSITION_FUTURE, FIELD_NAME: CARD_WORLD},
)

POSITIONS = (POSITION_PAST, POSITION_PRESENT, POSITION_FUTURE)
POSITION_LABELS = {
    POSITION_PAST: "Lo que te trajo hasta aquí",
    POSITION_PRESENT: "Lo que está vivo ahora",
    POSITION_FUTURE: "Una posibilidad en el horizonte",
    POSITION_DO: "Una acción que puedes considerar",
    POSITION_AVOID: "Algo que conviene observar o evitar",
    POSITION_CURRENT_SITUATION: "Lo que está ocurriendo ahora",
    POSITION_OPTION_A: "Una posibilidad para explorar",
    POSITION_OPTION_B: "Otra posibilidad para explorar",
    POSITION_SITUATION: "El contexto que te rodea",
    POSITION_OBSTACLE: "Lo que pide atención",
    POSITION_ADVICE: "Una orientación para avanzar",
}

READING_COPY: Final = {
    "page_title": "Tu lectura · Fire glass",
    "diary_open": "Mi diario",
    "diary_eyebrow": "TU ESPACIO DE REFLEXIÓN",
    "diary_title": "Diario de",
    "diary_title_emphasis": "lecturas.",
    "diary_close": "Cerrar diario",
    "diary_privacy": "Tus lecturas se guardan en este dispositivo.",
    "diary_empty": (
        "Aún no tienes lecturas guardadas. Cuando una lectura te acompañe, "
        "guárdala aquí."
    ),
    "diary_default_category": "Lectura",
    "diary_default_spread": SPREAD_TEXT[SPREAD_PAST_PRESENT_FUTURE][0],
    "diary_unknown_date": "Fecha desconocida",
    "diary_format_error": "El diario guardado tiene un formato inesperado.",
    "diary_read_error": "No se pudo leer el diario.",
    "diary_open_error": "No se pudo abrir el diario.",
    "stepper_label": "Progreso de la lectura",
    "welcome_eyebrow": "UN MOMENTO SOLO PARA TI",
    "welcome_heading_first": "Tómate un momento",
    "welcome_heading_connector": "para",
    "welcome_heading_emphasis": "respirar",
    "welcome_heading_last": "profundo.",
    "welcome_intro_first": "Este es tu espacio de claridad.",
    "welcome_intro_last": (
        "No hay respuestas correctas, solo las que resuenan contigo."
    ),
    "welcome_start": "Comenzar mi lectura",
    "welcome_whisper": "INHALA. EXHALA. ESTÁS AQUÍ.",
    "spread_step": "PASO 02 · ELIGE TU TIRADA",
    "spread_heading_first": "¿Qué te gustaría",
    "spread_heading_emphasis": "explorar",
    "spread_heading_last": "hoy?",
    "spread_intro": "Elige una tirada y el tema sobre el que buscas claridad.",
    "spread_group_label": "Elige el tipo de tirada",
    "category_step": "PASO 03 · TU INTENCIÓN",
    "category_heading_first": "¿Sobre qué aspecto de tu vida",
    "category_heading_connector": "buscas",
    "category_heading_emphasis": "claridad",
    "category_heading_last": "hoy?",
    "category_intro": "Elige lo que más se acerca a lo que estás viviendo.",
    "category_prompt": "ELIGE EL TEMA DE TU LECTURA",
    "category_group_label": "Elige el tema de tu lectura",
    "question_label": "TU PREGUNTA",
    "optional_label": "OPCIONAL",
    "question_placeholder": (
        "Escribe aquí tu pregunta o lo que te inquieta en este momento…"
    ),
    "question_display": "“{question}”",
    "back": "← Volver",
    "continue": "Continuar",
    "category_prefix": "· {category}",
    "shuffle_step": "PASO 04 · EL ENCUENTRO",
    "shuffle_heading_first": "Deja que la intuición",
    "shuffle_heading_connector": "marque el",
    "shuffle_heading_emphasis": "ritmo.",
    "shuffle_instruction": "Mantén tu pregunta en mente y mezcla el mazo.",
    "shuffle_button": "Mezclar las cartas",
    "reveal_reading": "Ver mi lectura",
    "selection_waiting_singular": "{count} carta espera por ti.",
    "selection_waiting_plural": "{count} cartas esperan por ti.",
    "card_singular": "carta",
    "cards_plural": "cartas",
    "selection_complete": (
        "Tus cartas te esperan. Cuando estés listo, descubre su mensaje."
    ),
    "selection_progress": (
        "Has elegido {count} de {required} cartas. Toca otra para continuar."
    ),
    "choice_aria_label": "Elegir carta {number}, {position}",
    "choice_prompt": "Toca para elegir",
    "choice_selected": "Elegida ✳",
    "shuffle_loading": (
        "Respira y mantén tu pregunta en mente mientras el mazo encuentra su lugar."
    ),
    "shuffle_choose_cards": "Elige las {count} cartas que te llamen.",
    "shuffle_error": "No pudimos mezclar el mazo. Inténtalo de nuevo.",
    "shuffle_network_error": (
        "No pudimos conectar con Fire glass. Comprueba que Uvicorn siga "
        "ejecutándose en esta dirección y vuelve a intentarlo."
    ),
    "generic_error": "Ocurrió un error inesperado.",
    "shuffle_ready": "Tu lectura está lista cuando tú lo estés.",
    "reading_step": "PASO 05 · TU LECTURA",
    "reading_default_title": "Una carta a la vez.",
    "previous_card": "Ver carta anterior",
    "next_card": "Ver carta siguiente",
    "card_aria_label": "Carta de tarot",
    "progress_aria_label": "Carta actual",
    "card_progress_aria_label": "Ver carta {number}: {position}",
    "swipe_hint": "DESLIZA O USA LAS FLECHAS PARA EXPLORAR",
    "show_cards": "← Ver las cartas",
    "next_card_action": "Siguiente carta",
    "finish_reading": "Reflexionar sobre mi lectura",
    "closing_step": "PASO 06 · INTEGRAR",
    "closing_heading_first": "Las cartas muestran tendencias,",
    "closing_heading_second": "pero tú tienes el poder de",
    "closing_heading_emphasis": "moldear tu destino.",
    "closing_prompt": "¿Qué acción tomarás hoy?",
    "save_reading": "Guardar en mi diario",
    "download_reading": "Descargar mis cartas",
    "finish_session": "Terminar sesión",
    "download_loading": "Preparando tus imágenes…",
    "download_generic_error": "No se pudo preparar la descarga de la lectura.",
    "download_filename": "lectura-fire-glass.zip",
    "download_content_disposition": 'attachment; filename="{filename}"',
    "download_success": "Descarga iniciada: incluye una imagen por cada carta.",
    "network_error": (
        "No pudimos conectar con Fire glass. Comprueba que el servidor siga activo."
    ),
    "download_error": "No se pudo descargar la lectura.",
    "saved_button": "Guardada en mi diario ✓",
    "save_success": (
        "Lectura guardada en este dispositivo. Puedes volver a ella desde el diario."
    ),
    "save_error_prefix": "No se pudo guardar la lectura: {error}",
    "save_generic_error": "No se pudo guardar la lectura en este dispositivo.",
    "session_expired": "Tu sesión expiró. Vuelve a iniciar sesión.",
    "session_validation_error": "No se pudo validar tu sesión. Inténtalo de nuevo.",
    "session_required": "Inicia sesión para continuar.",
    "access_token_invalid": "El token de acceso es inválido o expiró.",
    "download_positions_error": (
        "La lectura no incluye las posiciones de la tirada en orden."
    ),
    "duplicate_cards_error": "La lectura no puede repetir cartas.",
    "unknown_card_error": "La lectura contiene una carta no reconocida.",
    "svg_header": "TU LECTURA",
    "svg_brand": "FIRE GLASS",
    "svg_title_suffix": " — Fire glass",
    "svg_interpretation": "Interpretación",
    "svg_keywords": "PALABRAS CLAVE",
    "svg_focus": "PARA TENER EN CUENTA",
    "svg_footer": "Las cartas muestran tendencias; tú moldeas tu camino.",
    "footer_tagline": "LA INTUICIÓN ES UNA FORMA DE LUZ",
}

CATEGORY_TEXT = {
    CATEGORY_LOVE: (
        "Amor y relaciones",
        "En tus relaciones, considera cómo expresar lo que necesitas con honestidad y escuchar también los límites de la otra persona.",
    ),
    CATEGORY_WORK: (
        "Trabajo y finanzas",
        "En tu trabajo y tus recursos, busca un paso concreto que refleje esta idea y respete tus prioridades.",
    ),
    CATEGORY_GROWTH: (
        "Crecimiento personal",
        "En tu proceso personal, explora esta idea con curiosidad y sin exigirte resolverlo todo hoy.",
    ),
    CATEGORY_GENERAL: (
        "Lectura general",
        "En tu día a día, observa dónde aparece esta energía y qué pequeña decisión sí está en tus manos.",
    ),
}

CARD_TEXT = {
    CARD_FOOL: (
        ("Nuevos comienzos", "Espontaneidad", "Confianza"),
        "Se abre una posibilidad inesperada. Puedes avanzar con curiosidad, sin necesitar tener todas las respuestas, y cuidar a la vez aquello que es importante para ti.",
    ),
    CARD_MAGICIAN: (
        ("Iniciativa", "Recursos", "Acción"),
        "Ya cuentas con más herramientas de las que imaginas. Un paso concreto, nacido de tu intención, puede transformar una idea en algo real.",
    ),
    CARD_HIGH_PRIESTESS: (
        ("Intuición", "Silencio", "Sabiduría interior"),
        "Tal vez la respuesta no llegue haciendo más, sino escuchando mejor. Date espacio para observar lo que sientes antes de decidir.",
    ),
    CARD_EMPRESS: (
        ("Cuidado", "Abundancia", "Creatividad"),
        "Algo puede crecer cuando recibe atención paciente. Nutre tus vínculos, tus ideas y también tu propio bienestar.",
    ),
    CARD_EMPEROR: (
        ("Límites", "Estructura", "Estabilidad"),
        "Poner orden puede darte más libertad. Define qué necesitas y construye una base firme desde la que puedas avanzar.",
    ),
    CARD_HIEROPHANT: (
        ("Aprendizaje", "Valores", "Comunidad"),
        "Una conversación, una tradición o una persona de confianza puede ofrecerte otra perspectiva. Quédate con lo que se alinea con tus valores.",
    ),
    CARD_LOVERS: (
        ("Elección", "Conexión", "Coherencia"),
        "Una decisión importante pide honestidad contigo y con los demás. Busca el camino que refleje lo que de verdad valoras.",
    ),
    CARD_CHARIOT: (
        ("Dirección", "Determinación", "Avance"),
        "Hay energía disponible para moverte hacia adelante. Elige un rumbo y procura que tus distintas prioridades trabajen juntas.",
    ),
    CARD_STRENGTH: (
        ("Valentía", "Paciencia", "Compasión"),
        "La firmeza no siempre necesita imponerse. La paciencia y un trato amable hacia ti mismo pueden ser tu mayor fortaleza.",
    ),
    CARD_HERMIT: (
        ("Pausa", "Reflexión", "Claridad"),
        "Tomar distancia por un momento puede ayudarte a distinguir tu propia voz. No es necesario apresurar una respuesta que aún está madurando.",
    ),
    CARD_WHEEL_OF_FORTUNE: (
        ("Cambio", "Ciclos", "Oportunidad"),
        "Las circunstancias cambian y no todo está bajo tu control. Observa qué oportunidad trae este giro y qué sí puedes elegir ahora.",
    ),
    CARD_JUSTICE: (
        ("Equilibrio", "Honestidad", "Consecuencias"),
        "Mira la situación con claridad y considera las necesidades de cada parte. Una decisión coherente puede traer equilibrio, aunque requiera valentía.",
    ),
    CARD_HANGED_MAN: (
        ("Nueva perspectiva", "Pausa", "Soltar"),
        "Quizá avanzar signifique mirar el asunto de otra manera. Permítete pausar y dejar ir aquello que ya no te ayuda.",
    ),
    CARD_DEATH: (
        ("Transformación", "Cierre", "Renovación"),
        "Un ciclo puede estar cambiando de forma. Honrar lo que termina deja espacio para descubrir qué quieres llevar contigo.",
    ),
    CARD_TEMPERANCE: (
        ("Armonía", "Medida", "Integración"),
        "No hace falta resolverlo todo de golpe. Combinar paciencia con pequeños ajustes puede acercarte a un equilibrio sostenible.",
    ),
    CARD_DEVIL: (
        ("Apegos", "Conciencia", "Elección"),
        "Observa con curiosidad qué hábito, miedo o expectativa limita tu margen de acción. Reconocerlo puede abrir nuevas opciones.",
    ),
    CARD_TOWER: (
        ("Cambio repentino", "Verdad", "Reconstrucción"),
        "Una estructura puede estar pidiendo revisión. Aunque el cambio incomode, puedes elegir qué conservar y qué reconstruir de forma más auténtica.",
    ),
    CARD_STAR: (
        ("Esperanza", "Inspiración", "Confianza"),
        "Después de un período intenso, puede volver la sensación de posibilidad. Atiende lo que te devuelve calma y te ayuda a recuperar confianza.",
    ),
    CARD_MOON: (
        ("Emociones", "Incertidumbre", "Escucha"),
        "No todo está claro todavía, y eso está bien. Separa los hechos de los temores y date tiempo para comprender lo que sientes.",
    ),
    CARD_SUN: (
        ("Vitalidad", "Claridad", "Alegría"),
        "Hay espacio para reconocer lo que sí funciona y disfrutarlo sin culpa. La claridad compartida puede fortalecer tus vínculos y proyectos.",
    ),
    CARD_JUDGMENT: (
        ("Despertar", "Revisión", "Renovación"),
        "Una experiencia pasada puede ayudarte a responder de otra manera hoy. Escucha qué cambio te pide tu presente, sin juzgar tu recorrido.",
    ),
    CARD_WORLD: (
        ("Integración", "Logro", "Nuevo ciclo"),
        "Algo importante puede estar llegando a una conclusión. Reconoce cuánto has recorrido y permite que ese cierre abra un comienzo distinto.",
    ),
}
