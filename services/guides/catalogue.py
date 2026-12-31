"""Five-language navigation, destination names and user-facing instructions."""
LANG = ('en','ru','es','fr','zh')
LANG_NAMES = ('English','Русский','Español','Français','中文')
WORDS = {}

def rows(data):
    for line in data.strip().splitlines():
        key,*strings=line.split('|')
        if len(strings)!=5 or key in WORDS:
            raise ValueError(key)
        WORDS[key]=strings

def text(lang,key):
    return WORDS[key][LANG.index(lang)]

rows("""
france|France|Франция|Francia|France|法国
germany|Germany|Германия|Alemania|Allemagne|德国
indonesia|Indonesia|Индонезия|Indonesia|Indonésie|印度尼西亚
italy|Italy|Италия|Italia|Italie|意大利
japan|Japan|Япония|Japón|Japon|日本
netherlands|Netherlands|Нидерланды|Países Bajos|Pays-Bas|荷兰
portugal|Portugal|Португалия|Portugal|Portugal|葡萄牙
south-korea|South Korea|Южная Корея|Corea del Sur|Corée du Sud|韩国
spain|Spain|Испания|España|Espagne|西班牙
thailand|Thailand|Таиланд|Tailandia|Thaïlande|泰国
turkey|Turkey|Турция|Turquía|Turquie|土耳其
uae|United Arab Emirates|ОАЭ|Emiratos Árabes Unidos|Émirats arabes unis|阿联酋
uk|United Kingdom|Великобритания|Reino Unido|Royaume-Uni|英国
usa|United States|США|Estados Unidos|États-Unis|美国
india|India|Индия|India|Inde|印度
saudi-arabia|Saudi Arabia|Саудовская Аравия|Arabia Saudí|Arabie saoudite|沙特阿拉伯
pakistan|Pakistan|Пакистан|Pakistán|Pakistan|巴基斯坦
rwanda|Rwanda|Руанда|Ruanda|Rwanda|卢旺达
bhutan|Bhutan|Бутан|Bután|Bhoutan|不丹
timor-leste|Timor-Leste|Восточный Тимор|Timor Oriental|Timor oriental|东帝汶
dominica|Dominica|Доминика|Dominica|Dominique|多米尼克
tajikistan|Tajikistan|Таджикистан|Tayikistán|Tadjikistan|塔吉克斯坦
south-africa|South Africa|ЮАР|Sudáfrica|Afrique du Sud|南非
guinea-bissau|Guinea-Bissau|Гвинея-Бисау|Guinea-Bisáu|Guinée-Bissau|几内亚比绍
morocco|Morocco|Марокко|Marruecos|Maroc|摩洛哥
french-guiana|French Guiana|Французская Гвиана|Guayana Francesa|Guyane|法属圭亚那
hungary|Hungary|Венгрия|Hungría|Hongrie|匈牙利
malawi|Malawi|Малави|Malaui|Malawi|马拉维
martinique|Martinique|Мартиника|Martinica|Martinique|马提尼克
canada|Canada|Канада|Canadá|Canada|加拿大
azerbaijan|Azerbaijan|Азербайджан|Azerbaiyán|Azerbaïdjan|阿塞拜疆
kazakhstan|Kazakhstan|Казахстан|Kazajistán|Kazakhstan|哈萨克斯坦
mozambique|Mozambique|Мозамбик|Mozambique|Mozambique|莫桑比克
hong-kong|Hong Kong|Гонконг|Hong Kong|Hong Kong|香港
vietnam|Vietnam|Вьетнам|Vietnam|Viêt Nam|越南
argentina|Argentina|Аргентина|Argentina|Argentine|阿根廷
peru|Peru|Перу|Perú|Pérou|秘鲁
china|China|Китай|China|Chine|中国
home|All tools|Все инструменты|Herramientas|Tous les outils|全部工具
title|Everyday tools|На каждый день|Herramientas del día a día|Outils du quotidien|日常工具
headline|What do you need to do?|Что нужно сделать?|¿Qué necesitas hacer?|Que voulez-vous faire ?|今天想做什么？
lead|Compare travel data, turn a scan into text or plan a recording. Start here without an account.|Сравните eSIM, распознайте скан или оцените стоимость расшифровки. Начните без регистрации.|Compara eSIM, extrae texto de un documento o calcula el coste de transcribir audio. Empieza sin registrarte.|Comparez les eSIM, lisez un document scanné ou estimez le coût d’une transcription. Aucun compte requis pour commencer.|比较旅行流量套餐、提取扫描件文字或估算录音转写费用，无需注册即可开始。
find|Search tools or destinations|Поиск по задаче или стране|Buscar herramienta o destino|Rechercher un outil ou un pays|搜索工具或目的地
hint|Try “Japan”, “PDF” or “interview”|Например, «Турция», PDF, интервью|Prueba «Japón», «PDF» o «entrevista»|Essayez « Japon », « PDF » ou « entretien »|试试“日本”、“PDF”或“采访”
none|No results. Try a country or a shorter word.|Нет совпадений. Введите страну или часть слова.|Sin resultados. Prueba con otro término.|Aucun résultat. Essayez un mot plus court.|没有结果，请尝试较短的关键词。
travel|Travel|Поездки|Viajes|Voyages|旅行
audio|Recordings|Записи|Grabaciones|Enregistrements|录音
documents|Documents|Документы|Documentos|Documents|文档
research|Research|Источники|Investigación|Recherche|资料查证
carrier-authority-check|FMCSA carrier check by USDOT or MC|Проверка FMCSA перевозчика по USDOT и MC|Consulta FMCSA de transportistas USDOT y MC|Vérification FMCSA transporteur USDOT et MC|USDOT 与 MC 承运人查询（FMCSA）
pay-with-usdt|Pay for an eSIM with USDT|Оплатить eSIM в USDT|Pagar una eSIM con USDT|Payer une eSIM en USDT|用 USDT 支付 eSIM
esim|Compare travel eSIMs|Сравнить eSIM для поездки|Comparar eSIM de viaje|Comparer les eSIM de voyage|比较旅行 eSIM
choose|Where are you going?|Куда вы едете?|¿Adónde viajas?|Où partez-vous ?|你要去哪里？
local|On this device|На устройстве|En tu dispositivo|Sur cet appareil|本机处理
quote|Provider quote|Цена поставщика|Precio del proveedor|Devis du fournisseur|服务商报价
guide|Guide|Инструкция|Guía|Guide|指南
open|Open|Открыть|Abrir|Ouvrir|打开
featured|Start with a task|Выберите задачу|Elige una tarea|Choisissez une tâche|选择任务
more|More tools|Другие инструменты|Más herramientas|Autres outils|更多工具
privacy|Local tools process your input in this browser. Quotes and purchases have separate steps. Check the provider’s terms before paying.|Локальные инструменты обрабатывают данные в браузере. Запрос цены и покупка выполняются отдельно. Перед оплатой проверьте условия поставщика.|Las herramientas locales procesan los datos en tu navegador. Pedir el precio y comprar son pasos distintos. Revisa las condiciones antes de pagar.|Les outils locaux traitent les données dans votre navigateur. Le devis et le paiement sont distincts. Vérifiez les conditions avant de payer.|本机工具在浏览器内处理数据。询价和购买是两个独立的步骤。付款前请确认服务商条款。
ad|ModelMarket may earn a commission on Atli purchases. Tutu links identify ModelMarket as the source.|При покупке у Atli сервис ModelMarket может получить комиссию. Ссылки Tutu отмечают ModelMarket как источник.|ModelMarket puede recibir una comisión por las compras en Atli. Los enlaces de Tutu identifican a ModelMarket como origen.|ModelMarket peut recevoir une commission sur les achats chez Atli. Les liens Tutu indiquent la provenance ModelMarket.|通过 Atli 购买时，ModelMarket 可能会获得佣金。Tutu 链接将 ModelMarket 标记为来源。
compare|Compare plans|Сравнение тарифов|Comparar planes|Comparer les forfaits|比较套餐
country-title|{country} eSIM: prices and plan comparison|eSIM {country}: цены и сравнение тарифов|eSIM {country}: precios y comparación de planes|eSIM {country} : prix et comparaison des forfaits|{country} eSIM：价格与套餐比较
country-lead|{country} eSIM from ${price} for 1 GB over 7 days. Compare Tutu and Atli prices and buy from the seller you choose.|{country}: eSIM от ${price} за 1 ГБ на 7 дней. Сравните цены Tutu и Atli и купите у выбранного продавца.|{country}: eSIM desde ${price} por 1 GB y 7 días. Compara los precios de Tutu y Atli y compra con el vendedor que elijas.|{country} : eSIM dès {price} $ pour 1 Go sur 7 jours. Comparez les prix de Tutu et d’Atli et achetez chez le vendeur de votre choix.|{country} eSIM：1 GB 7 天低至 ${price}。比较 Tutu 和 Atli 的价格，并在所选卖家处购买。
intro|Compare Tutu and Atli prices in USD. Choose a price to see the seller’s terms. A dash means no matching offer was found.|Сравните цены Tutu и Atli в долларах США. Нажмите на цену, чтобы открыть условия продавца. Прочерк означает, что точный вариант не найден.|Compara los precios en USD de Tutu y Atli. Pulsa un precio para ver las condiciones del vendedor. Un guion indica que falta una oferta equivalente.|Comparez les prix en USD de Tutu et d’Atli. Cliquez sur un prix pour consulter les conditions du vendeur. Un tiret indique l’absence d’offre équivalente.|比较 Tutu 和 Atli 的美元报价。点击价格查看卖家条款。横线表示未找到匹配的套餐。
allowance|Plan|Тариф|Plan|Forfait|套餐
checked|Checked|Проверено|Comprobado|Vérifié le|核对时间
days|days|дн.|días|jours|天
gb|GB|ГБ|GB|Go|GB
mb|MB|МБ|MB|Mo|MB
planner|Which plan fits your trip?|Какой тариф подходит?|¿Qué plan te conviene?|Quel forfait choisir ?|哪个套餐适合你？
duration|Trip days|Дней в поездке|Días de viaje|Durée en jours|旅行天数
daily|MB per day|МБ в день|MB por día|Mo par jour|每天 MB
extra|Extra MB for downloads|Ещё МБ на загрузки|MB extra para descargas|Mo en plus pour les téléchargements|下载额外所需 MB
method|Adjust the example using your phone’s data counter. We use 1,000 MB per GB and check both the data limit and validity. Verify coverage and activation before buying.|Замените пример данными из настроек телефона. Считаем 1 ГБ за 1 000 МБ и учитываем срок действия. Уточните покрытие и момент активации у продавца.|Ajusta el ejemplo con el consumo de tu teléfono. Usamos 1.000 MB por GB y comprobamos el volumen y la duración. Confirma la cobertura y la activación antes de comprar.|Adaptez l’exemple avec le relevé de votre téléphone. Le calcul utilise 1 000 Mo par Go et vérifie aussi la durée. Confirmez la couverture et l’activation avant l’achat.|请按手机的实际流量调整示例。按每 GB 1,000 MB 计算，同时考虑流量与有效期。购买前请核实覆盖范围和激活时间。
network|Networks listed by Atli|Сети по данным Atli|Redes según Atli|Réseaux indiqués par Atli|Atli 列出的网络
budget|Data calculator|Расчёт трафика|Calculadora de datos|Calcul de données|流量计算器
trip-data-link|Check whether 1 GB will cover your trip|Проверьте, хватит ли 1 ГБ на поездку|Comprueba si 1 GB te alcanza para el viaje|Vérifiez si 1 Go suffit pour votre voyage|计算旅行期间 1 GB 流量是否够用
lower|Lower price|Выгоднее|Menor precio|Prix le plus bas|价格较低
refresh|Refresh prices|Обновить цены|Actualizar precios|Actualiser les prix|更新价格
jpNote|Check whether your provider needs a local phone number and whether your phone supports eSIM before you buy. The quote is for one week of data. It does not confirm voice or SMS service.|До оплаты проверьте поддержку eSIM телефоном и уточните у продавца, нужен ли местный номер. Цена относится к трафику на неделю. Звонки и SMS уточняйте отдельно.|Antes de pagar, confirma si necesitas un número local y si tu móvil admite eSIM. El precio cubre datos para una semana. Consulta aparte las llamadas y los SMS.|Avant l’achat, vérifiez si un numéro local est nécessaire et si votre téléphone accepte les eSIM. Le prix couvre une semaine de données. Vérifiez séparément les appels et les SMS.|购买前请确认是否需要当地号码，以及手机是否支持 eSIM。此处报价对应一周的流量，请另行核实通话及短信服务。
""")

rows("""
srt-to-text|Turn SRT or VTT into text|Преобразовать SRT или VTT в текст|Pasar SRT o VTT a texto|Convertir SRT ou VTT en texte|把 SRT 或 VTT 转为文本
podcast-transcription-cost|Estimate podcast transcription costs|Рассчитать цену расшифровки подкаста|Calcular el coste de transcribir un pódcast|Estimer la transcription d’un podcast|估算播客转写费用
image-to-pdf|Turn a photo into a PDF|Сохранить фото в PDF|Convertir una foto en PDF|Convertir une photo en PDF|把照片转成 PDF
remove-line-breaks|Remove line breaks from PDF text|Убрать переносы строк из PDF|Quitar saltos de línea de un PDF|Supprimer les sauts de ligne d’un PDF|移除 PDF 文本中的换行
clean-tracking-links|Remove tracking from a link|Очистить ссылку от трекеров|Quitar rastreadores de un enlace|Nettoyer un lien de suivi|删除链接中的跟踪参数
compare-text|Compare two versions of a text|Сравнить две версии текста|Comparar dos versiones de un texto|Comparer deux versions d’un texte|比较两个版本的文本
srt-to-text-tip|Keep speaker names and dialogue, remove timestamps and cue numbers. Use UTF-8 subtitles with blank lines between cues. Keep the original file for timing.|Останутся реплики и имена говорящих, без номеров и времени. Нужны субтитры в UTF-8 с пустыми строками между блоками. Сохраните оригинал с таймкодами.|Conserva el diálogo sin números ni tiempos. Usa subtítulos UTF-8 con una línea vacía entre bloques. Guarda el original para consultar los tiempos.|Conservez les paroles sans les numéros ni les horaires. Utilisez des sous-titres UTF-8 avec une ligne vide entre les blocs. Gardez le fichier original pour retrouver les repères.|保留对白和说话人，移除编号和时间戳。请使用 UTF-8 字幕，各段之间留空行。保留原始文件方便核对时间。
podcast-transcription-cost-tip|One duration per line, from 00:06 to 24:00:00. Speech is Cheap charges 0.01 USDC per started five minutes, rounded up separately for each file.|По одной длительности в строке, от 00:06 до 24:00:00. У Speech is Cheap каждые начатые пять минут стоят 0,01 USDC. Округление отдельно для каждого файла.|Una duración por línea, de 00:06 a 24:00:00. Speech is Cheap cobra 0,01 USDC por bloque de cinco minutos iniciado. Cada archivo se redondea por separado.|Une durée par ligne, de 00:06 à 24:00:00. Speech is Cheap facture 0,01 USDC par tranche de cinq minutes entamée, arrondie par fichier.|每行一个时长，从 00:06 到 24:00:00。Speech is Cheap 每五分钟收费 0.01 USDC，每个文件分别向上取整。
image-to-pdf-tip|Fit a JPEG or PNG of up to 12 MB onto one sheet. Review the small print before saving. The PDF contains an image.|Разместите JPEG или PNG до 12 МБ на одном листе. Проверьте мелкий шрифт перед сохранением. PDF будет содержать изображение.|Coloca un JPEG o PNG de hasta 12 MB en una hoja. Comprueba la letra pequeña antes de guardar. El PDF contendrá una imagen.|Placez une image JPEG ou PNG de 12 Mo maximum sur une page. Vérifiez les petits caractères avant de sauvegarder. Le PDF contiendra une image.|把最大 12 MB 的 JPEG 或 PNG 放在一张纸上。保存前请检查小字。生成的 PDF 包含图片。
remove-line-breaks-tip|Paste one column at a time. Blank lines preserve paragraphs. Check hyphenated words before joining them.|Вставляйте по одной колонке. Пустая строка сохраняет абзац. Перед склейкой проверьте слова с дефисами.|Pega una columna cada vez. Las líneas vacías conservan los párrafos. Revisa los guiones antes de unir palabras.|Collez une colonne à la fois. Les lignes vides séparent les paragraphes. Vérifiez les traits d’union avant de recoller les mots.|每次粘贴一栏，空行将保留段落。合并之前请检查连字符。
clean-tracking-links-tip|Keep language, page and fragment. Remove common tracking fields without visiting the link. Avoid private and signed URLs.|Сохраните язык, номер страницы и якорь. Удалите распространённые рекламные метки без открытия сайта. Не вставляйте закрытые и подписанные ссылки.|Conserva idioma, página y fragmento. Quita los parámetros de seguimiento sin abrir la web. Evita enlaces privados o firmados.|Gardez la langue, la page et le fragment. Retirez les paramètres de suivi sans ouvrir le site. Évitez les liens privés ou signés.|保留语言、页码和片段，不访问网站即可删除常见跟踪参数。请勿使用私密链接或签名链接。
compare-text-tip|Up to 600 words per version. Spaces are ignored. Deletions are crossed out and additions underlined.|До 600 слов на версию. Пробелы не учитываются. Удаления зачёркнуты, добавления подчёркнуты.|Hasta 600 palabras por versión. Se ignoran espacios. Las palabras eliminadas se tachan y las nuevas se subrayan.|Maximum 600 mots par version. Les espaces sont ignorés. Les suppressions sont barrées et les ajouts soulignés.|每个版本最多 600 个词。忽略空白差异，删除的内容显示删除线，新增内容显示下划线。
paste|Paste text|Вставьте текст|Pegar texto|Collez le texte|粘贴文字
before|Earlier text|Исходный текст|Texto original|Texte initial|旧版本
after|New text|Новый текст|Texto nuevo|Nouveau texte|新版本
hyphens|Join words split at a hyphen|Соединить слова на переносе|Unir palabras cortadas con guion|Recoller les mots coupés|合并因连字符断开的词
save|Save|Сохранить|Guardar|Enregistrer|保存
copy|Copy result|Копировать результат|Copiar resultado|Copier le résultat|复制结果
clear|Clear|Очистить|Borrar|Effacer|清空
paper|Paper size|Формат бумаги|Tamaño del papel|Format du papier|纸张大小
first|Quote the first file|Узнать цену первого файла|Cotizar el primer archivo|Devis pour le premier fichier|获取第一个文件的报价
scan-to-text|Read a scan or receipt|Распознать скан или чек|Leer un escaneo o recibo|Lire un document scanné|识别扫描件或收据
pdf-info|Check a PDF before sending|Проверить PDF перед отправкой|Revisar un PDF antes de enviarlo|Vérifier un PDF avant l’envoi|发送前检查 PDF
web-search|Find sources for a claim|Найти первоисточник|Buscar fuentes para una afirmación|Trouver les sources d’une affirmation|查找论据来源
prepaid-budget|Check a prepaid balance|Рассчитать остаток на карте|Calcular el saldo de una tarjeta|Calculer le solde d’une carte|计算预付卡余额
interview-transcription|Plan a one-hour interview|Расшифровать часовое интервью|Planificar una entrevista de una hora|Préparer un entretien d’une heure|规划一小时采访
transcription|Get a transcription quote|Узнать цену расшифровки|Cotizar una transcripción|Obtenir un devis de transcription|查询转写价格
""")

rows("""
widgets|Embed tools|Виджеты для сайта|Insertar herramientas|Intégrer les outils|嵌入工具
embed|Copy this HTML into your site. The links open ModelMarket in a new tab.|Вставьте HTML на сайт. Ссылки открывают ModelMarket в новой вкладке.|Copia el HTML en tu sitio. Los enlaces abren ModelMarket en otra pestaña.|Copiez le HTML sur votre site. Les liens ouvrent ModelMarket dans un nouvel onglet.|将 HTML 复制到你的网站，链接将在新标签页打开 ModelMarket。
minutes|Minutes|Минуты|Minutos|Minutes|分钟
seconds|Seconds|Секунды|Segundos|Secondes|秒
files|Local audio or video|Аудио или видео с устройства|Audio o vídeo local|Fichier audio ou vidéo local|本机音频或视频
interview|One hour costs 0.12 USDC. Twenty separate three-minute clips cost 0.20 USDC. Only the duration goes to the quote form.|Час стоит 0,12 USDC. Двадцать отдельных трёхминутных записей стоят 0,20 USDC. В форму перейдёт только длительность.|Una hora cuesta 0,12 USDC. Veinte clips de tres minutos cuestan 0,20 USDC. Solo se transfiere la duración al formulario.|Une heure coûte 0,12 USDC. Vingt extraits de trois minutes coûtent 0,20 USDC. Seule la durée passe au formulaire.|一小时收费 0.12 USDC。分成二十个三分钟片段需 0.20 USDC。只有时长会带入询价表。
public|Direct public audio or video URL|Прямая публичная ссылка на аудио или видео|Enlace público directo al audio o vídeo|Lien public direct du fichier audio ou vidéo|公开的音频或视频直链
consent|Only use recordings you can share publicly. Requesting a quote sends the URL and duration through ModelMarket to Speech is Cheap. Payment in USDC on Base is separate.|Используйте только записи, которые можно публиковать. При запросе цены ссылка и длительность уйдут через ModelMarket в Speech is Cheap. Оплата в USDC в сети Base отдельно.|Usa solo grabaciones públicas. La solicitud envía la URL y la duración a Speech is Cheap mediante ModelMarket. El pago en USDC en Base se hace por separado.|Uniquement des enregistrements publics. La demande transmet le lien et la durée à Speech is Cheap via ModelMarket. Le paiement en USDC sur Base est séparé.|仅使用允许公开的录音。询价时，链接与时长将通过 ModelMarket 发送给 Speech is Cheap。需另行在 Base 上用 USDC 支付。
demo|Use the example|Взять пример|Usar el ejemplo|Utiliser l’exemple|使用示例
play|Play sample|Послушать пример|Reproducir ejemplo|Écouter l’exemple|播放示例
human|No public link or wallet?|Нет публичной ссылки или кошелька?|¿Sin enlace público ni cartera (wallet)?|Pas de lien public ni de portefeuille (wallet) ?|没有公开链接或钱包？
humanFree|Speech is Cheap’s free page for clips up to three minutes|Бесплатная страница Speech is Cheap для отрывков до трёх минут|Página gratuita de Speech is Cheap para clips de hasta tres minutos|Page gratuite de Speech is Cheap pour des extraits jusqu’à trois minutes|Speech is Cheap 的免费页面，可转写三分钟以内的片段
share|Share this page|Поделиться страницей|Compartir esta página|Partager cette page|分享此页面
shareTrip|Share this trip plan|Поделиться планом поездки|Compartir este plan de viaje|Partager ce plan de voyage|分享此行程方案
humanFreeNote|A file from your device or a recording, no account.|Файл с устройства или запись с микрофона, без регистрации.|Un archivo de tu dispositivo o una grabación, sin registrarte.|Un fichier de votre appareil ou un enregistrement, sans compte.|可选择设备上的文件或直接录音，无需注册。
humanPaid|Pay-as-you-go plan|Тариф с оплатой по минутам|Plan de pago por uso|Formule à l’usage|按量付费方案
humanPaidNote|For a whole recording: $0.002 per audio minute by card, used with an API key. Speech is Cheap’s terms apply. Checked 17 Dec 2026.|Для целой записи: 0,002 доллара за минуту аудио, оплата картой, работа через ключ API. Действуют условия Speech is Cheap. Проверено 17 декабря 2026 года.|Para una grabación completa: 0,002 USD por minuto de audio con tarjeta, mediante una clave de API. Se aplican las condiciones de Speech is Cheap. Comprobado el 17 de diciembre de 2026.|Pour un enregistrement entier : 0,002 USD par minute d’audio, par carte, avec une clé d’API. Les conditions de Speech is Cheap s’appliquent. Vérifié le 17 décembre 2026.|完整录音：每分钟音频 0.002 美元，银行卡支付，通过 API 密钥使用。适用 Speech is Cheap 的条款。核对时间：2026 年 12 月 17 日。
paid|English sample from a paid test|Английский образец из оплаченного теста|Ejemplo en inglés de una prueba de pago|Exemple en anglais issu d’un essai payant|付费测试的英语示例
scan-to-text-tip|One English page up to 12 MB. The OCR engine downloads on first use. Check totals, dates and decimal points against the original.|Одна страница на английском до 12 МБ. При первом запуске загрузится модуль OCR. Сверьте суммы, даты и десятичные знаки с оригиналом.|Una página en inglés de hasta 12 MB. El motor OCR se descarga la primera vez. Verifica importes, fechas y decimales.|Une page en anglais de 12 Mo maximum. Le moteur OCR se télécharge à la première utilisation. Vérifiez les montants, dates et décimales.|仅限一页英文，最大 12 MB。首次使用将下载 OCR 引擎。请核对金额、日期和小数点。
pdf-info-tip|Check page count and size locally, up to 25 MB. Password protection may block reading. Empty metadata does not guarantee anonymity.|Проверьте размер и число страниц на устройстве, до 25 МБ. Пароль может помешать чтению. Пустые метаданные не гарантируют анонимности.|Comprueba páginas y tamaño localmente, hasta 25 MB. Una contraseña puede impedir la lectura. Los metadatos vacíos no garantizan el anonimato.|Vérifiez localement le nombre de pages et la taille, jusqu’à 25 Mo. Un mot de passe peut bloquer la lecture. Des métadonnées vides ne garantissent pas l’anonymat.|本机检查页数与大小，最大 25 MB。密码可能阻止读取。元数据为空并不代表匿名。
pages|Page limit|Лимит страниц|Límite de páginas|Limite de pages|页数上限
size|Size limit|Лимит размера|Tamaño máximo|Taille limite|文件大小上限
ocr|The quote sends only our example PDF to HALOWERK. Your file stays on this device. No payment is made.|Для расчёта цены HALOWERK получит только наш образец PDF. Ваш файл останется на устройстве. Списаний нет.|Solo se envía el PDF de ejemplo a HALOWERK para cotizar. Tu archivo queda en tu dispositivo. No se realiza ningún pago.|Seul notre exemple PDF est envoyé à HALOWERK pour le devis. Votre fichier reste sur votre appareil. Aucun paiement.|仅向 HALOWERK 发送示例 PDF 以获取报价。你的文件保留在本机，不会扣款。
api|Run the command in a POSIX shell with curl to request a price. It sends the public URL or search to the provider. OCR uses the sample and Python 3. Never share private data.|Запустите команду в POSIX-оболочке с curl, чтобы узнать цену. Поставщик получит публичную ссылку или поисковый запрос. Для OCR нужны образец и Python 3. Не передавайте личные данные.|Ejecuta el comando con curl en una terminal POSIX para consultar el precio. Se enviará al proveedor el enlace público o la consulta. OCR usa el ejemplo y Python 3. Evita datos privados.|Exécutez la commande avec curl dans un terminal POSIX pour obtenir un prix. Le fournisseur reçoit le lien public ou la recherche. L’OCR utilise l’exemple et Python 3. Évitez les données privées.|在 POSIX 终端用 curl 运行命令询价，公开链接或查询将发给服务商。OCR 使用示例和 Python 3。切勿分享隐私数据。
search|Search query|Поисковый запрос|Consulta|Requête|搜索词
domain|Optional domain|Домен по желанию|Dominio opcional|Domaine facultatif|限定域名（可选）
source|Source title|Заголовок источника|Título de la fuente|Titre de la source|来源标题
finding|Finding|Вывод|Conclusión|Conclusion|结论
web-search-tip|Open DuckDuckGo to share the query with that search engine. Check the original date and author before saving a citation.|При открытии DuckDuckGo запрос уйдёт поисковику. Проверьте дату и автора первоисточника, затем сохраните ссылку с выводом.|Al abrir DuckDuckGo compartes la consulta con el buscador. Verifica la fecha y el autor antes de guardar la cita.|En ouvrant DuckDuckGo, vous lui transmettez la recherche. Vérifiez la date et l’auteur avant de conserver la référence.|打开 DuckDuckGo 会将查询发送给该搜索引擎。保存引用前请核对原文的日期和作者。
prepaid-budget-tip|A $5 Laso card covered our $2.75 bus ticket. A second ticket would exceed the balance by $0.50. This calculator issues no cards. Confirm fees and acceptance first.|С карты Laso на 5 долларов мы оплатили билет за 2,75. На второй не хватило бы 0,50 доллара. Калькулятор не выпускает карты. Проверьте комиссии и приём карты.|Pagamos un billete de 2,75 USD con una tarjeta Laso de 5 USD. Faltarían 0,50 USD para otro. Aquí no se emiten tarjetas. Comprueba comisiones y aceptación.|La carte Laso de 5 USD a couvert notre billet de 2,75 USD. Il manquerait 0,50 USD pour un second billet. Cet outil ne délivre pas de carte. Vérifiez les frais et l’acceptation.|我们用 5 美元 Laso 卡支付了 2.75 美元车票。再买一张将差 0.50 美元。计算器不发卡，请先确认手续费和商户是否接受。
fare|Fare|Цена билета|Tarifa|Tarif|票价
tickets|Tickets|Билетов|Billetes|Billets|票数
fees|Other fees|Комиссии|Otros cargos|Autres frais|其他费用
balance|Balance|Баланс|Saldo|Solde|余额
return|Return trip|Туда и обратно|Ida y vuelta|Aller-retour|往返
used|Data used|Расход трафика|Datos usados|Données utilisées|已用流量
week|Will 1 GB last a week in Japan? Enter recent mobile data use and the number of days measured.|Хватит ли 1 ГБ на неделю в Японии? Введите расход мобильного интернета и число дней замера.|¿Basta 1 GB para una semana en Japón? Indica el consumo de datos móviles y los días medidos.|1 Go suffit-il pour une semaine au Japon ? Indiquez la consommation mobile et la durée du relevé.|在日本一周 1 GB 够吗？请输入近期移动流量和统计天数。
""")

# Distinct itineraries match the days and data examples in prices.TRIPS.
rows("""
france-trip|Paris to Lyon|В поезде из Парижа в Лион пригодятся сохранённые билеты и карты обоих городов. Добавьте трафик на отправку фото.|Guarda billetes y mapas para el tren de París a Lyon. Cuenta las fotos que enviarás en ruta.|Pour Paris–Lyon, gardez les billets et les plans hors ligne. Comptez les photos envoyées dans le train.|巴黎到里昂乘火车时，请离线保存车票与两地地图，预留途中上传照片的流量。
germany-trip|Berlin trade fair|На выставке в Берлине может понадобиться заново скачать презентацию. Проверьте, разрешена ли раздача на ноутбук.|En una feria de Berlín, suma la descarga de la presentación y verifica si puedes compartir datos con el portátil.|Pour un salon à Berlin, ajoutez le poids de la présentation et vérifiez le partage de connexion.|在柏林参展时，记得计入演示文件的下载量，并核实能否给电脑开热点。
indonesia-trip|Bali and Java|Неделя на Бали и выходные на Яве потребуют больше семи дней связи. Уточните покрытие в обоих местах.|Una semana en Bali y un fin de semana en Java superan siete días. Comprueba ambas coberturas.|Une semaine à Bali et un week-end à Java dépassent sept jours. Vérifiez la couverture sur les deux îles.|巴厘岛一周加爪哇周末超过七天，请确认两地覆盖。
italy-trip|Rome to Venice|В Риме, Флоренции и Венеции проверьте размер музейных аудиогидов и скачайте их по Wi-Fi.|En Roma, Florencia y Venecia revisa el tamaño de las audioguías y descárgalas por wifi.|À Rome, Florence et Venise, vérifiez le poids des audioguides et téléchargez-les en Wi-Fi.|在罗马、佛罗伦萨和威尼斯，先查看博物馆语音导览大小，尽量用 Wi-Fi 下载。
netherlands-trip|Amsterdam to Rotterdam|Перед поездкой из Амстердама в Роттердам сохраните билет. Оставьте трафик на пересадки и изменения расписания.|Guarda el billete de Ámsterdam a Róterdam y reserva datos para cambios de horario y transbordos.|Gardez votre billet Amsterdam–Rotterdam hors ligne et réservez des données pour les correspondances.|从阿姆斯特丹到鹿特丹请提前保存车票，为换乘和时刻变动预留流量。
portugal-trip|Lisbon and Porto|Для удалённой работы в Лиссабоне и Порту заложите резерв на видеозвонок, если пропадёт Wi-Fi.|Para trabajar en Lisboa y Oporto, reserva datos para una videollamada si falla el wifi.|Pour travailler à Lisbonne et Porto, prévoyez un appel vidéo en cas de panne Wi-Fi.|在里斯本和波尔图远程办公时，为 Wi-Fi 中断时的视频通话预留流量。
south-korea-trip|Seoul and Busan|Для Сеула и Пусана заранее скачайте корейский словарь. Учтите поиск адресов онлайн.|Descarga el diccionario coreano antes de visitar Seúl y Busan. Cuenta las búsquedas de direcciones.|À Séoul et Busan, téléchargez le dictionnaire coréen à l’avance et comptez les recherches d’adresses.|前往首尔与釜山时先下载韩语词库，预留在线查地址的流量。
spain-trip|Barcelona to Madrid|При поездке из Барселоны в Мадрид с друзьями суммируйте расход всех, кто подключится к точке доступа.|De Barcelona a Madrid con amigos, suma el consumo de quienes usarán tu conexión compartida.|Entre Barcelone et Madrid, additionnez les usages des amis qui partageront la connexion.|和朋友从巴塞罗那前往马德里，共用热点时请合计所有人的用量。
thailand-trip|A week in Thailand|Неделя в Таиланде с выездом из Бангкока на остров. Сохраните билеты на паром и адрес отеля.|Una semana en Tailandia, de Bangkok a una isla. Guarda los billetes del ferry y la dirección del hotel.|Une semaine en Thaïlande, de Bangkok à une île. Gardez les billets de ferry et l’adresse de l’hôtel.|泰国一周行程，从曼谷前往海岛。请保存船票与酒店地址。
turkey-trip|Istanbul weekend|На выходные в Стамбуле проверьте момент активации eSIM и заранее сохраните адрес отеля.|Para un fin de semana en Estambul, confirma cuándo se activa la eSIM y guarda la dirección del hotel.|Pour un week-end à Istanbul, vérifiez le début de validité et gardez l’adresse de votre hôtel.|伊斯坦布尔周末游，请确认 eSIM 激活时间并保存酒店地址。
uae-trip|Dubai and Abu Dhabi|Для Дубая и Абу-Даби сохраните оба адреса. Проверьте покрытие отдельно, если поедете дальше за пределы ОАЭ.|Guarda ambas direcciones en Dubái y Abu Dabi. Si sales de los EAU verifica la cobertura aparte.|Gardez les adresses à Dubaï et Abou Dabi. Vérifiez la couverture si vous quittez les Émirats.|请保存迪拜和阿布扎比的地址，离开阿联酋时另查覆盖。
uk-trip|London to Edinburgh|Лондон и Эдинбург за восемь дней. Тариф на неделю закончится до обратного поезда даже при остатке трафика.|Londres y Edimburgo en ocho días. El plan semanal caducará antes del tren de vuelta aunque sobren datos.|Huit jours à Londres et Édimbourg. Un forfait de sept jours expirera avant le train de retour même avec des données restantes.|伦敦和爱丁堡八日游，即使流量有剩余，七天套餐也会在返程前过期。
usa-trip|California road trip|Перед автопутешествием по Калифорнии скачайте карты. Проверьте покрытие на трассе, учтите музыку и раздачу интернета.|Para recorrer California en coche, descarga mapas, comprueba la cobertura y suma la música y los datos compartidos.|Sur les routes de Californie, téléchargez les cartes, vérifiez la couverture et comptez la musique et le partage de connexion.|加州自驾前请下载地图，确认沿途覆盖并计入音乐和热点用量。
india-trip|Delhi to Jaipur|Дели, Агра и Джайпур на поезде: сохраните билеты и адреса отелей заранее. Учтите трафик в пути между городами.|Delhi, Agra y Jaipur en tren: guarda billetes y direcciones antes de salir. Cuenta los datos de los trayectos.|Delhi, Agra et Jaipur en train : enregistrez billets et adresses avant le départ. Comptez les données des trajets.|乘火车游德里、阿格拉和斋浦尔：出发前保存车票和酒店地址，并算上途中的流量。
saudi-arabia-trip|Riyadh and Jeddah|Деловая поездка в Эр-Рияд и Джидду: заложите видеозвонок в день, если офисный Wi-Fi недоступен.|Viaje de trabajo a Riad y Yeda: reserva datos para una videollamada diaria si no tienes wifi de oficina.|Déplacement professionnel à Riyad et Djeddah : prévoyez une visioconférence par jour sans Wi-Fi de bureau.|利雅得和吉达出差：如果用不了办公室 Wi-Fi，请为每天一次视频通话预留流量。
pakistan-trip|Lahore and Islamabad|Лахор и Исламабад у родных: долгие видеозвонки домой расходуют больше всего. Сохраните адреса офлайн.|Lahore e Islamabad en familia: las videollamadas largas son lo que más gasta. Guarda las direcciones sin conexión.|Lahore et Islamabad en famille : les longs appels vidéo consomment le plus. Enregistrez les adresses hors ligne.|在拉合尔和伊斯兰堡探亲：长时间视频通话最耗流量，请提前离线保存地址。
rwanda-trip|Kigali and the parks|Кигали и три дня в национальных парках: скачайте карты и разрешения в городе, у парков связь может быть слабее.|Kigali y tres días en los parques: descarga mapas y permisos en la ciudad, cerca de los parques puede haber menos señal.|Kigali et trois jours dans les parcs : téléchargez cartes et permis en ville, le réseau peut faiblir près des parcs.|基加利和三天国家公园行程：在市区下载地图和许可证，公园附近信号可能较弱。
bhutan-trip|Paro and Thimphu|Паро, Тхимпху и поход по долине: в горах связи может не быть часами. Сохраните маршрут и контакт гида офлайн.|Paro, Timbu y una caminata por el valle: en la montaña puede no haber señal durante horas. Guarda la ruta y el contacto del guía.|Paro, Thimphou et une randonnée en vallée : en montagne, le réseau peut manquer pendant des heures. Gardez l’itinéraire et le contact du guide hors ligne.|帕罗、廷布和山谷徒步：山里可能几小时没有信号，请离线保存行程和向导联系方式。
timor-leste-trip|Dili and Atauro|Дили и остров Атауро: скачайте расписание парома и карты в столице на случай слабого сигнала на острове.|Dili y la isla de Atauro: descarga los horarios del ferry y los mapas en la capital por si la señal falla en la isla.|Dili et l’île d’Atauro : téléchargez les horaires du ferry et les cartes dans la capitale au cas où le réseau serait faible sur l’île.|帝力和阿陶罗岛：在首都下载渡轮时刻表和地图，以防岛上信号不佳。
dominica-trip|Hiking week|Неделя походов и горячих источников: сохраните карты троп заранее. Если плывёте с другого острова, проверьте зону действия тарифа.|Una semana de senderismo y aguas termales: guarda los mapas de las rutas. Si llegas en ferry desde otra isla, comprueba la cobertura del plan.|Une semaine de randonnée et de sources chaudes : enregistrez les cartes des sentiers. Si vous arrivez en ferry d’une autre île, vérifiez la zone du forfait.|一周徒步和温泉之旅：提前保存步道地图。如果从其他岛屿乘渡轮过来，请确认套餐的覆盖范围。
tajikistan-trip|Dushanbe and the Pamirs|Душанбе и Памирский тракт: на горной дороге связи может не быть по несколько дней. Скачайте карты всего маршрута в городе.|Dusambé y la carretera del Pamir: en la montaña puedes pasar días sin señal. Descarga los mapas de toda la ruta en la ciudad.|Douchanbé et la route du Pamir : en montagne, vous pouvez rester plusieurs jours sans réseau. Téléchargez les cartes de tout l’itinéraire en ville.|杜尚别和帕米尔公路：山路上可能连续几天没有信号，请在市区下载全程地图。
south-africa-trip|Cape Town road trip|Кейптаун и Садовый маршрут на машине: скачайте маршрут по Wi-Fi и добавьте навигацию на каждый день в пути.|Ciudad del Cabo y la Ruta Jardín en coche: descarga la ruta con wifi y suma la navegación de cada día.|Le Cap et la Route des Jardins en voiture : téléchargez l’itinéraire en Wi-Fi et ajoutez la navigation de chaque jour.|开普敦和花园大道自驾：用 Wi-Fi 下载路线，并算上每天导航的流量。
guinea-bissau-trip|Bissau and the Bijagós|Бисау и острова Бижагош: сохраните расписание лодок и контакт отеля до отъезда из столицы. На островах рассчитывайте на офлайн.|Bisáu y las islas Bijagós: guarda los horarios de los barcos y el contacto del alojamiento antes de salir de la capital.|Bissau et les îles Bijagos : enregistrez les horaires des bateaux et le contact du lodge avant de quitter la capitale.|比绍和比热戈斯群岛：离开首都前保存船期和住宿联系方式，岛上请做好离线准备。
morocco-trip|Marrakech to Essaouira|Марракеш, Атлас и Эс-Сувейра: офлайн-карта медины сэкономит трафик. Учтите загрузку видео, если публикуете в поездке.|Marrakech, el Atlas y Esauira: un mapa sin conexión de la medina ahorra datos. Cuenta los vídeos que subas.|Marrakech, l’Atlas et Essaouira : une carte hors ligne de la médina économise des données. Comptez les vidéos que vous publiez.|马拉喀什、阿特拉斯山和索维拉：离线的老城地图能省流量，发视频的话请把上传也算进去。
french-guiana-trip|Cayenne and Kourou|Кайенна и запуск в Куру: сохраните детали трансфера и расписание по Wi-Fi. Учтите трафик, если будете вести трансляцию.|Cayena y un lanzamiento en Kourou: guarda los traslados y el horario con wifi. Cuenta los datos si vas a retransmitirlo.|Cayenne et un lancement à Kourou : enregistrez transferts et horaires en Wi-Fi. Comptez les données si vous diffusez en direct.|卡宴和库鲁的火箭发射：用 Wi-Fi 保存接送信息和时间表，如果要直播请算上流量。
hungary-trip|Budapest weekend|Длинные выходные в Будапеште: тарифа на 7 дней хватит с запасом, выбирайте по объёму. Скачайте схему транспорта по Wi-Fi.|Fin de semana largo en Budapest: un plan de 7 días sobra en tiempo, elige por datos. Descarga el mapa de transporte con wifi.|Long week-end à Budapest : un forfait de 7 jours suffit largement en durée, choisissez selon les données. Téléchargez le plan des transports en Wi-Fi.|布达佩斯长周末：7 天套餐时间绰绰有余，请按流量选择，并用 Wi-Fi 下载交通图。
malawi-trip|Lilongwe and the lake|Лилонгве и озеро Малави: сохраните дорогу к отелю и расписание автобусов до выезда из города.|Lilongüe y el lago Malaui: guarda cómo llegar al alojamiento y los horarios de autobús antes de salir de la ciudad.|Lilongwe et le lac Malawi : enregistrez l’accès au lodge et les horaires de bus avant de quitter la ville.|利隆圭和马拉维湖：离开市区前保存住宿路线和巴士时刻。
martinique-trip|Martinique by car|Фор-де-Франс и пляжи на машине: скачайте карту острова. Если поедете на соседний остров, проверьте, работает ли там тариф.|Fort-de-France y las playas en coche: descarga el mapa de la isla. Si saltas a otra isla, comprueba que el plan funcione allí.|Fort-de-France et les plages en voiture : téléchargez la carte de l’île. Si vous changez d’île, vérifiez que le forfait y fonctionne.|法兰西堡和海滩自驾：下载全岛地图。如果要去邻近岛屿，请确认套餐在那里可用。
canada-trip|Vancouver to Banff|Из Ванкувера в Банф на машине: на горных трассах бывают участки без связи, скачайте маршрут по Wi-Fi. Учтите музыку и раздачу интернета.|De Vancouver a Banff por carretera: en la montaña hay tramos sin cobertura, descarga la ruta con wifi. Suma la música y el punto de acceso.|De Vancouver à Banff par la route : certaines portions de montagne sont sans réseau, téléchargez l’itinéraire en Wi-Fi. Ajoutez la musique et le partage de connexion.|从温哥华自驾到班夫：山区公路有无信号路段，请用 Wi-Fi 下载路线，并算上音乐和热点共享。
azerbaijan-trip|Baku and Gobustan|Баку и поездка в Гобустан: сохраните место встречи с туром и адрес отеля. Основной расход в городе — такси и карты.|Bakú y una excursión a Gobustán: guarda el punto de encuentro y la dirección del hotel. En ciudad gastan más los taxis y los mapas.|Bakou et une excursion à Gobustan : enregistrez le point de rendez-vous et l’adresse de l’hôtel. En ville, taxis et cartes consomment le plus.|巴库和戈布斯坦一日游：保存集合地点和酒店地址。在城市里，打车和地图用得最多。
kazakhstan-trip|Almaty and the mountains|Алматы и горы рядом: скачайте схемы троп и канатной дороги в городе. Дни за рулём с навигацией считайте отдельно.|Almaty y las montañas cercanas: descarga en la ciudad la información de rutas y teleféricos. Cuenta aparte los días de conducción.|Almaty et les montagnes voisines : téléchargez en ville les infos sur les sentiers et le téléphérique. Comptez à part les jours de route.|阿拉木图和周边山区：在市区下载步道和缆车信息，自驾导航的日子请单独计算。
mozambique-trip|Maputo and Tofo|Мапуту и побережье в Тофу: сохраните билеты на автобус или самолёт. Загрузку фото планируйте на вечера с устойчивым сигналом.|Maputo y la costa de Tofo: guarda los billetes de autobús o avión. Deja las subidas de fotos para las noches con buena señal.|Maputo et la côte à Tofo : enregistrez vos billets de bus ou d’avion. Gardez l’envoi des photos pour les soirs où le réseau est stable.|马普托和托福海岸：保存巴士或机票信息，照片留到晚上信号稳定时再上传。
hong-kong-trip|Hong Kong and Macau|Четыре дня в Гонконге с поездкой в Макао: проверьте, работает ли тариф в Макао. В городе трафик уходит на карты, билеты и оплату.|Cuatro días en Hong Kong con excursión a Macao: comprueba si el plan funciona en Macao. En ciudad gastan los mapas, las entradas y los pagos.|Quatre jours à Hong Kong avec une journée à Macao : vérifiez que le forfait fonctionne à Macao. En ville, cartes, billets et paiements consomment.|香港四天加澳门一日游：请确认套餐在澳门可用。在城市里，地图、购票和支付都会用流量。
vietnam-trip|Hanoi to Ho Chi Minh City|От Ханоя до Хошимина за двенадцать дней: тариф на 7 дней закончится раньше поездки. Сохраняйте брони перед ночными переездами.|De Hanói a Ciudad Ho Chi Minh en doce días: un plan de 7 días caduca antes de que termine el viaje. Guarda las reservas antes de los trayectos nocturnos.|De Hanoï à Hô Chi Minh-Ville en douze jours : un forfait de 7 jours expire avant la fin du voyage. Enregistrez vos réservations avant les trajets de nuit.|十二天从河内到胡志明市：7 天套餐会在行程结束前到期，夜间车程前请保存好订单。
argentina-trip|Buenos Aires and Patagonia|Буэнос-Айрес и Патагония: скачайте карты юга в столице. Для дней в Патагонии берите меньший расход: связь там есть не везде.|Buenos Aires y la Patagonia: descarga los mapas del sur en la capital. Cuenta menos datos para los días en la Patagonia, donde no siempre hay señal.|Buenos Aires et la Patagonie : téléchargez les cartes du sud dans la capitale. Comptez moins de données pour la Patagonie, où le réseau manque par endroits.|布宜诺斯艾利斯和巴塔哥尼亚：在首都下载南部地图。巴塔哥尼亚并非处处有信号，那几天可按较低用量估算。
peru-trip|Lima to Machu Picchu|Лима, Куско и Мачу-Пикчу: сохраните входной билет и билеты на поезд офлайн. Трафик считайте для вечеров в Куско, а не для тропы.|Lima, Cusco y Machu Picchu: guarda la entrada y los billetes de tren sin conexión. Cuenta los datos para las noches en Cusco, no para el camino.|Lima, Cusco et le Machu Picchu : gardez l’entrée et les billets de train hors ligne. Comptez les données pour les soirées à Cusco, pas pour le sentier.|利马、库斯科和马丘比丘：离线保存门票和火车票。流量按库斯科的晚上估算，而不是徒步途中。
china-trip|Beijing to Shanghai|Пекин и Шанхай на скоростном поезде: установите карты, переводчик и платёжные приложения до отъезда. Сохраните адреса иероглифами.|Pekín y Shanghái en tren de alta velocidad: instala mapas, traductor y apps de pago antes de salir. Guarda las direcciones en caracteres chinos.|Pékin et Shanghai en train à grande vitesse : installez cartes, traducteur et applis de paiement avant le départ. Gardez les adresses en caractères chinois.|乘高铁游北京和上海：出发前装好地图、翻译和支付应用，并保存中文地址。
""")
