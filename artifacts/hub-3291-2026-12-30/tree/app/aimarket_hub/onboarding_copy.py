"""Localized entry points; the detailed API reference is explicitly English."""

COPY = {
    "en": [
        "Developers",
        "Integration examples",
        "Choose your route",
        "Start with public discovery. Registration, collateral and paid calls are separate explicit steps.",
        "Provider workspace",
        "Consumer workspace",
        "Publication checklist",
        "Account and connection",
        "Technical reference (English)"
    ],
    "ru": [
        "Разработчикам",
        "Примеры интеграции",
        "Выберите свой маршрут",
        "Начните с публичного обнаружения. Регистрация, залог и платные вызовы выполняются отдельно и явно.",
        "Проект поставщика",
        "Проект потребителя",
        "Шаги публикации",
        "Аккаунт и подключение",
        "Технический справочник (на английском)"
    ],
    "es": [
        "Desarrolladores",
        "Ejemplos de integración",
        "Elija su ruta",
        "Empiece con el descubrimiento público. El registro, la garantía y las invocaciones de pago son pasos separados y explícitos.",
        "Proyecto de proveedor",
        "Proyecto de consumidor",
        "Pasos de publicación",
        "Cuenta y conexión",
        "Referencia técnica (en inglés)"
    ],
    "fr": [
        "Développeurs",
        "Exemples d'intégration",
        "Choisissez votre parcours",
        "Commencez par la découverte publique. L'inscription, la garantie et les appels payants sont des étapes distinctes et explicites.",
        "Projet fournisseur",
        "Projet consommateur",
        "Étapes de publication",
        "Compte et connexion",
        "Référence technique (en anglais)"
    ],
    "zh": [
        "开发者",
        "集成示例",
        "选择您的路径",
        "从公开发现开始。注册、抵押和付费调用是独立且明确的步骤。",
        "提供方项目",
        "使用方项目",
        "发布步骤",
        "账户与连接",
        "技术参考（英语）"
    ]
}

ESIM_FIRST_CALL = {
    "en": (
        "Try a free eSIM quote",
        "Run this command to see up to two data plans for the Netherlands and a Hub receipt for the call. No API key or wallet is needed. The demo seller provides quotes only.",
    ),
    "ru": (
        "Запросите бесплатную котировку eSIM",
        "Команда покажет до двух тарифов для Нидерландов и квитанцию Hub за вызов. Ключ API и кошелёк не нужны. Демо-продавец выдаёт только котировки.",
    ),
    "es": (
        "Pruebe una cotización gratuita de eSIM",
        "Este comando muestra hasta dos planes de datos para los Países Bajos y un recibo de la invocación del Hub. No necesita clave de API ni cartera. El vendedor de demostración solo ofrece cotizaciones.",
    ),
    "fr": (
        "Essayez un devis eSIM gratuit",
        "Cette commande affiche jusqu’à deux forfaits de données pour les Pays-Bas et un reçu d’appel du Hub. Aucune clé API ni aucun portefeuille ne sont nécessaires. Le vendeur de démonstration fournit uniquement des devis.",
    ),
    "zh": (
        "试用免费 eSIM 报价",
        "运行此命令可查看最多两个荷兰流量套餐，并获得 Hub 调用收据。无需 API 密钥或钱包。演示卖家仅提供报价。",
    ),
}

X402_DELIVERY_EXAMPLE = {
    "en": (
        "Check x402 delivery with JobCheck",
        "In a test purchase for 0.002 USDC on Base, AIMarket set buyer-side criteria before paying. "
        "AIMarket operated both sides of the purchase. "
        "JobCheck checked the response against those criteria and signed the verdict. "
        "Peter Ansinger independently checked that signature and the digest of the criteria.",
        "JobCheck 0.2.0 added a buyer-reported payment reference to the signed record. "
        "In a follow-up test, AIMarket matched that reference to the payment nonce in its signed receipt. "
        "Check the transfer separately on Base.",
        "Ansinger’s cross-check",
        "Merged payment field PR",
    ),
    "ru": (
        "Проверка доставки x402 через JobCheck",
        "В тестовой покупке за 0,002 USDC в Base AIMarket задал критерии покупателя до оплаты. "
        "Покупатель и продавец в этом тесте — AIMarket. "
        "JobCheck проверил ответ по этим критериям и подписал вердикт. "
        "Питер Анзингер независимо сверил подпись и хеш критериев.",
        "В JobCheck 0.2.0 в подписанной записи появилось поле для платежа, указанного покупателем. "
        "В повторном тесте AIMarket сверил это поле с nonce платежа в подписанной квитанции. "
        "Сам перевод проверяется отдельно в Base.",
        "Сверка Анзингера",
        "Принятый PR с полем платежа",
    ),
    "es": (
        "Verificar una entrega x402 con JobCheck",
        "En una compra de prueba de 0,002 USDC en Base, AIMarket fijó los criterios del comprador antes de pagar. "
        "AIMarket actuó como comprador y vendedor. "
        "JobCheck comprobó la respuesta frente a esos criterios y firmó el veredicto. "
        "Peter Ansinger verificó de forma independiente la firma y el hash de los criterios.",
        "JobCheck 0.2.0 añadió al registro firmado una referencia de pago proporcionada por el comprador. "
        "En otra prueba, AIMarket comprobó que la referencia coincidía con el nonce de pago de su recibo firmado. "
        "La transferencia se comprueba por separado en Base.",
        "Verificación de Ansinger",
        "PR aceptado del campo de pago",
    ),
    "fr": (
        "Vérifier une livraison x402 avec JobCheck",
        "Lors d’un achat de test de 0,002 USDC sur Base, AIMarket a fixé les critères de l’acheteur avant de payer. "
        "AIMarket jouait les deux rôles, acheteur et vendeur. "
        "JobCheck a comparé la réponse à ces critères et signé son verdict. "
        "Peter Ansinger a vérifié séparément la signature et l’empreinte des critères.",
        "JobCheck 0.2.0 a ajouté au rapport signé une référence de paiement fournie par l’acheteur. "
        "Lors d’un second test, AIMarket a vérifié qu’elle correspondait au nonce de paiement dans son reçu signé. "
        "Le transfert se vérifie séparément sur Base.",
        "Vérification d’Ansinger",
        "PR intégré pour le champ de paiement",
    ),
    "zh": (
        "用 JobCheck 核验 x402 交付",
        "在 Base 上一笔 0.002 USDC 的测试购买中，AIMarket 在付款前设定了买方的验收条件。"
        "AIMarket 同时作为买方和卖方参与了这次测试。"
        "JobCheck 按这些条件检查了响应，并为判定结果签名。Peter Ansinger 独立核验了签名和条件的哈希。",
        "JobCheck 0.2.0 在签名记录中加入了由买方提供的付款标识。"
        "在随后一次测试中，AIMarket 核实了该标识与其签名回执中的付款 nonce 一致。"
        "转账需要在 Base 链上单独核验。",
        "Ansinger 的独立核验",
        "已合并的付款字段 PR",
    ),
}
