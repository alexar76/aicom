"""Ni Biashara's carrier check, with an unpaid quote and official-source example."""
from html import escape
from pathlib import Path

from catalogue import LANG, text

KEY = 'carrier-authority-check'
ROUTE = 'freight/' + KEY
HERE = Path(__file__).resolve().parent
SAFER = 'https://safer.fmcsa.dot.gov/query.asp?query_type=queryCarrierSnapshot&query_param=USDOT&query_string=44110'

COPY = {}
for line in """
lead|Look up US motor carriers by USDOT or MC number before tendering a load. Request an exact price from Ni Biashara or open the official FMCSA record.|Проверьте перевозчика США по номеру USDOT или MC перед передачей груза. Узнайте цену Ni Biashara или откройте официальную запись FMCSA.|Consulta transportistas de EE. UU. por USDOT o MC antes de asignar una carga. Solicita el precio de Ni Biashara o abre el registro oficial de FMCSA.|Vérifiez un transporteur américain par numéro USDOT ou MC avant de confier un chargement. Demandez le prix Ni Biashara ou ouvrez le registre officiel FMCSA.|托运前按 USDOT 或 MC 编号查询美国承运人。获取 Ni Biashara 的准确报价，或打开 FMCSA 官方记录。
rate|per carrier lookup during the pilot|за одну проверку в период пилота|por consulta durante el piloto|par consultation pendant le pilote|试点期间每次查询
dates|24 Dec 2026 – 7 Jan 2027, 00:00 UTC|24 декабря 2026 — 7 января 2027, 00:00 UTC|24 dic 2026 – 7 ene 2027, 00:00 UTC|24 déc. 2026 – 7 janv. 2027, 00:00 UTC|2026 年 12 月 24 日至 2027 年 1 月 7 日 00:00 UTC
pending|Pilot validation in progress. The quote is available; paid delivery is being checked.|Пилот проходит проверку. Котировка доступна, платная выдача проверяется.|Validación del piloto en curso. El precio está disponible; se está verificando la entrega de pago.|Validation du pilote en cours. Le devis est disponible ; la livraison payante est en cours de vérification.|试点正在验证。报价可用，付费交付仍在验证中。
verified|Paid delivery verified on 24 December 2026 with requests from the US and from Europe.|Платная выдача проверена 24 декабря 2026 года запросами из США и из Европы.|Entrega de pago verificada el 24 de diciembre de 2026 con peticiones desde EE. UU. y desde Europa.|Livraison payante vérifiée le 24 décembre 2026 avec des requêtes depuis les États-Unis et depuis l’Europe.|2026 年 12 月 24 日已通过美国和欧洲发出的请求验证付费交付。
ended|The pilot window has ended. Request the current standard price.|Период пилота завершён. Запросите актуальную стандартную цену.|El piloto ha terminado. Solicita el precio estándar actual.|Le pilote est terminé. Demandez le tarif standard actuel.|试点已结束，请获取当前标准报价。
lookup|Check a carrier|Проверить перевозчика|Consultar un transportista|Vérifier un transporteur|查询承运人
identifier|Identifier type|Тип номера|Tipo de identificador|Type d’identifiant|编号类型
number|Carrier number|Номер перевозчика|Número del transportista|Numéro du transporteur|承运人编号
sample|Use the Greyhound example|Пример Greyhound|Usar el ejemplo Greyhound|Utiliser l’exemple Greyhound|使用 Greyhound 示例
quote|Get an exact quote · free|Получить точную цену · бесплатно|Obtener precio exacto · gratis|Obtenir le prix exact · gratuit|免费获取准确报价
official|Open official FMCSA record · free|Открыть официальную запись FMCSA · бесплатно|Abrir el registro oficial FMCSA · gratis|Ouvrir le registre officiel FMCSA · gratuit|免费打开 FMCSA 官方记录
data|The quote sends your carrier number to Ni Biashara via ModelMarket. Paid calls are separately approved and use your own x402-compatible wallet on Base.|Котировка отправляет номер перевозчика в Ni Biashara через ModelMarket. Покупка выполняется отдельно, через ваш совместимый с x402 кошелёк в Base.|El presupuesto envía el número a Ni Biashara mediante ModelMarket. La compra se realiza por separado con tu cartera x402 en Base.|Le devis transmet le numéro à Ni Biashara via ModelMarket. L’achat se fait séparément avec votre portefeuille x402 sur Base.|询价通过 ModelMarket 将编号发送给 Ni Biashara。购买需使用自己的 Base 网络 x402 兼容钱包另行授权。
waiting|Requesting the provider’s price…|Запрашиваем цену поставщика…|Solicitando el precio…|Demande de devis en cours…|正在获取服务商报价…
invalid|Enter a USDOT number (up to 8 digits) or an MC number (up to 7 digits).|Введите USDOT (до 8 цифр) или MC (до 7 цифр).|Introduce USDOT (hasta 8 dígitos) o MC (hasta 7).|Saisissez un USDOT (8 chiffres maximum) ou un MC (7 maximum).|请输入最多 8 位 USDOT 或最多 7 位 MC 编号。
error|The quote is temporarily unavailable or its terms have changed. Try again later.|Цена временно недоступна или её условия изменились. Повторите позже.|El precio no está disponible o sus condiciones han cambiado. Inténtalo más tarde.|Le devis est indisponible ou ses conditions ont changé. Réessayez plus tard.|报价暂不可用或条款已变更，请稍后重试。
quoteReady|Provider quote received. Review the terms before a separate paid request.|Котировка получена. Проверьте условия перед отдельной оплатой.|Precio confirmado. Revisa las condiciones antes de pagar.|Devis reçu. Vérifiez les conditions avant de payer.|已获取报价。付款前请检查条款。
valid|Valid for (seconds)|Срок действия (секунды)|Válido durante (segundos)|Validité (secondes)|有效期（秒）
copy|Copy quote instructions for an agent|Копировать инструкцию для агента|Copiar instrucciones para un agente|Copier les instructions pour un agent|复制代理询价指令
payCopy|Copy x402 purchase instructions|Копировать инструкцию оплаты x402|Copiar instrucciones de compra x402|Copier les instructions d’achat x402|复制 x402 购买指令
copied|Copied.|Скопировано.|Copiado.|Copié.|已复制。
copyError|Select and copy the text below.|Выделите и скопируйте текст ниже.|Selecciona y copia el texto.|Sélectionnez et copiez le texte.|请选择并复制下方文本。
example|What the carrier record contains|Какие данные содержит запись|Qué contiene el registro|Contenu du dossier transporteur|承运人记录包含什么
exampleNote|Official FMCSA SAFER example, source snapshot 18 Dec 2026. A Ni Biashara paid response is a separate test.|Пример из FMCSA SAFER, снимок от 18 декабря 2026. Платный ответ Ni Biashara проверяется отдельно.|Ejemplo oficial de FMCSA SAFER, captura del 18 dic 2026. La respuesta de pago se verifica por separado.|Exemple officiel FMCSA SAFER, relevé du 18 déc. 2026. La réponse payante fait l’objet d’un test distinct.|FMCSA SAFER 官方示例，2026 年 12 月 18 日快照。Ni Biashara 付费响应另行测试。
active|USDOT status: ACTIVE|Статус USDOT: ACTIVE|Estado USDOT: ACTIVO|Statut USDOT : ACTIF|USDOT 状态：有效
authority|Authority: passengers and property (except household goods)|Полномочия: пассажиры и грузы (кроме перевозки домашнего имущества)|Autorización: pasajeros y mercancías (excepto mudanzas)|Autorisation : passagers et marchandises (hors déménagement)|运营许可：客运和货运（不含家居搬运）
fields|The provider describes legal name, operating authority, safety rating, fleet size, crash and inspection summaries, and risk flags in its JSON response.|Поставщик заявляет юридическое наименование, полномочия, рейтинг безопасности, размер парка, сводки аварий и проверок, индикаторы риска в JSON.|El proveedor indica razón social, autorización, calificación de seguridad, flota, resúmenes de accidentes e inspecciones y alertas de riesgo en JSON.|Le fournisseur annonce la raison sociale, l’autorisation, la note de sécurité, la flotte, les bilans d’accidents et de contrôles et les alertes dans sa réponse JSON.|服务商说明其 JSON 响应包含法定名称、运营许可、安全评级、车队规模、事故和检查摘要及风险标记。
estimate|Budget repeated checks|Бюджет повторных проверок|Presupuesto para consultas repetidas|Budget de consultations répétées|批量查询预算
checks|Number of lookups|Число проверок|Número de consultas|Nombre de consultations|查询次数
estimateNote|Estimate at 0.03 USDC per call during the pilot. Review the live price before paying. After the pilot, the standard SKU is quoted instead.|Расчёт по 0,03 USDC за вызов в пилоте. Проверьте актуальную цену перед оплатой. После пилота используется стандартный SKU.|Estimación a 0,03 USDC durante el piloto. Confirma la tarifa antes de pagar. Luego se cotiza el SKU estándar.|Estimation à 0,03 USDC pendant le pilote. Vérifiez le prix avant paiement. Ensuite, le devis concerne le SKU standard.|按试点每次 0.03 USDC 估算。支付前请确认最新价格。试点结束后将获取标准 SKU 报价。
workflow|For brokers, dispatchers and agent developers|Для брокеров, диспетчеров и разработчиков агентов|Para corredores, despachadores y desarrolladores|Pour courtiers, répartiteurs et développeurs d’agents|面向货运经纪人、调度员及代理开发者
before|Confirm the carrier’s legal name and identifier against the official source before onboarding or tendering.|Сверьте юридическое название и номер с официальным источником перед подключением перевозчика или передачей груза.|Confirma la razón social y el identificador con la fuente oficial antes de asignar una carga.|Comparez la raison sociale et le numéro à la source officielle avant intégration ou attribution.|在接入承运人或分配货物之前，对照官方来源核实名称和编号。
limits|A carrier lookup is one input to due diligence. Check applicable insurance, current authority, safety information and your own onboarding requirements separately.|Проверка перевозчика — часть комплексной проверки. Отдельно проверяйте страхование, текущие полномочия, безопасность и требования вашей компании.|Una consulta es parte de la diligencia debida. Verifica por separado seguros, autorización vigente, seguridad y tus requisitos de alta.|Une consultation fait partie de la diligence raisonnable. Vérifiez séparément assurance, autorisation actuelle, sécurité et vos exigences internes.|承运人查询只是尽职调查的一部分。另行核验保险、当前许可、安全信息和自身入驻要求。
provider|Ni Biashara provider catalogue|Каталог поставщика Ni Biashara|Catálogo de Ni Biashara|Catalogue Ni Biashara|Ni Biashara 服务目录
privacy|MCP privacy policy|Политика конфиденциальности MCP|Política de privacidad MCP|Politique de confidentialité MCP|MCP 隐私政策
""".strip().splitlines():
    key, *values = line.split('|')
    if len(values) != len(LANG):
        raise ValueError(key)
    COPY[key] = values


def page(lang, shell):
    def t(key):
        return escape(COPY[key][LANG.index(lang)])

    rate = f"""<div class="carrier-rate"><small>Ni Biashara × ModelMarket</small>
<strong>0.03 <span>USDC</span></strong><p>{t('rate')}</p><time>{t('dates')}</time></div>"""
    body = f"""<p id="pilotState" class="carrier-state" data-verified="{t('verified')}" data-ended="{t('ended')}">{t('pending')}</p>
<div class="columns carrier-columns"><section class="tool">
<h2>{t('lookup')}</h2>
<form id="carrierForm" novalidate>
<div class="inputs carrier-inputs"><label>{t('identifier')}<select id="carrierType"><option value="dot">USDOT</option><option value="mc">MC</option></select></label>
<label>{t('number')}<input id="carrierNumber" value="44110" inputmode="numeric" autocomplete="off" maxlength="16" required></label></div>
<button id="carrierSample" type="button" class="secondary">{t('sample')}</button>
<button class="button" id="carrierQuote" type="submit">{t('quote')}</button>
</form>
<a id="carrierOfficial" href="{escape(SAFER)}" target="_blank" rel="noopener noreferrer">{t('official')} ↗</a>
<p>{t('data')}</p>
<p id="carrierMessage" role="status" data-wait="{t('waiting')}" data-invalid="{t('invalid')}" data-error="{t('error')}" data-ready="{t('quoteReady')}"></p>
<section id="carrierOffer" class="result" hidden><strong id="carrierAmount"></strong><p>{t('valid')}: <span id="carrierExpiry"></span></p><span id="carrierRecipient"></span>
<button id="carrierPayCopy" type="button" hidden data-copied="{t('copied')}" data-error="{t('copyError')}">{t('payCopy')}</button><p id="carrierPayStatus" role="status"></p></section>
<details><summary>{t('copy')}</summary><pre id="carrierInstructions" tabindex="0"></pre>
<button id="carrierCopy" type="button" data-copied="{t('copied')}" data-error="{t('copyError')}">{t('copy')}</button><p id="carrierCopyStatus" role="status"></p></details>
</section>
<article class="carrier-example"><h2>{t('example')}</h2><div class="carrier-record">
<div><small>USDOT 44110 · MC-1515</small><h3>Greyhound Lines Inc.</h3><span class="carrier-ok">{t('active')}</span></div>
<p>{t('authority')}</p><small>{t('exampleNote')}</small><a href="{escape(SAFER)}" target="_blank" rel="noopener noreferrer">FMCSA SAFER ↗</a></div>
<p>{t('fields')}</p><h2>{t('estimate')}</h2>
<label>{t('checks')}<input id="carrierCount" type="number" min="1" max="100000" step="1" value="100"></label>
<div class="result" aria-live="polite"><strong id="carrierBudget">3.00 USDC</strong><small>{t('estimateNote')}</small></div>
</article></div>
<section class="carrier-workflow"><h2>{t('workflow')}</h2><p>{t('before')}</p><p>{t('limits')}</p>
<p><a href="https://agents.nibiashara.biz/catalog" rel="noopener">{t('provider')} ↗</a> · <a href="/tools/privacy">{t('privacy')} ↗</a></p></section>"""
    html = shell(lang, ROUTE, 'research', text(lang, KEY), COPY['lead'][LANG.index(lang)], body, hero_side=rate)
    return html.replace('</head>', '<link rel="stylesheet" href="/services/carrier.css"><script defer src="/services/carrier.js"></script></head>', 1)
