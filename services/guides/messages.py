"""Translate literal UI strings only. Keep API fields, values and user input untouched."""
import json
from catalogue import LANG

MESSAGES = """
View plan on |Открыть тариф у |Ver plan en |Voir le forfait chez |查看套餐 ·\x20
Check the latest prices with the sellers before choosing a plan.|Перед выбором тарифа уточните цены у продавцов.|Consulta los precios actualizados antes de elegir un plan.|Vérifiez les tarifs auprès des vendeurs avant de choisir.|选择套餐前，请向商家确认最新价格。
Review the episode link and duration before requesting a quote.|Проверьте ссылку на выпуск и длительность перед запросом цены.|Comprueba el enlace del episodio y su duración antes de pedir el precio.|Vérifiez le lien et la durée de l’épisode avant de demander un devis.|询价前请核对节目链接和时长。
Duration filled in. Paste the public recording link to get a quote.|Длительность уже указана. Вставьте публичную ссылку на запись для расчёта цены.|Ya tienes la duración. Pega el enlace público de la grabación para consultar el precio.|Durée renseignée. Collez le lien public de l’enregistrement pour obtenir un devis.|已填好时长。请粘贴录音的公开链接获取报价。
1 / 3 · Loading OCR engine (4 MB)…|1 / 3 · Загрузка модуля OCR (4 МБ)…|1 / 3 · Descargando el motor OCR (4 MB)…|1 / 3 · Chargement du moteur OCR (4 Mo)…|1 / 3 · 下载 OCR 引擎（4 MB）…
2 / 3 · Loading English data (3 MB)…|2 / 3 · Загрузка английской модели (3 МБ)…|2 / 3 · Descargando datos de inglés (3 MB)…|2 / 3 · Chargement des données pour l’anglais (3 Mo)…|2 / 3 · 下载英语模型（3 MB）…
Use whole numbers for days and data. Enter zero if there are no downloads.|Введите целые числа. Без загрузок укажите ноль.|Usa números enteros y cero si no hay descargas.|Utilisez des entiers et zéro sans téléchargement.|请输入整数，无需下载时填零。
These prices are over two days old. Check both sellers for current offers.|Ценам больше двух дней. Проверьте у продавцов.|Precios de hace más de dos días. Consulta a los vendedores.|Prix de plus de deux jours. Vérifiez chez les vendeurs.|价格超过两天，请向卖家核实。
No single plan shown covers this trip. Check longer or larger packages with the sellers.|Ни один тариф не покрывает поездку. Уточните другие варианты у продавцов.|Ningún plan cubre el viaje. Consulta otras opciones.|Aucun forfait ne suffit. Consultez les autres offres.|所列单个套餐均不够，请咨询卖家。
Lowest listed price that fits · $|Минимальная подходящая цена · $|Precio mínimo adecuado · $|Prix minimal adapté · $|适用套餐最低价 · $
 or | или | o | ou | 或\x20
 day| дн.| día| jour| 天
 days| дн.| días| jours| 天
 MB · | МБ · | MB · | Mo · | MB ·\x20
 GB / | ГБ / | GB / | Go / | GB /\x20
 file(s) · | файл(ов) · | archivo(s) · | fichier(s) · | 个文件 ·\x20
 five-minute block(s)| блоков по 5 мин| bloques de 5 min| tranches de 5 min| 个五分钟计费段
Choose a readable JPEG or PNG up to 12 MB.|Выберите JPEG или PNG до 12 МБ.|Elige JPEG o PNG de hasta 12 MB.|Choisissez un JPEG ou PNG de 12 Mo maximum.|请选择最大 12 MB 的 JPEG 或 PNG。
Use SRT or VTT timestamps and a blank line between cues.|Нужны таймкоды SRT или VTT и пустые строки между блоками.|Usa tiempos SRT o VTT y separa bloques con líneas vacías.|Utilisez les horaires SRT ou VTT et séparez les blocs par une ligne vide.|请使用 SRT 或 VTT 时间戳，段间留空行。
Enter one duration per line, from 00:06 to 24:00:00.|По одному значению от 00:06 до 24:00:00 в строке.|Una duración por línea de 00:06 a 24:00:00.|Une durée par ligne de 00:06 à 24:00:00.|每行一个时长，从 00:06 到 24:00:00。
Enter a public HTTP or HTTPS URL.|Введите публичный HTTP или HTTPS адрес.|Introduce una URL HTTP o HTTPS pública.|Saisissez une URL HTTP ou HTTPS publique.|请输入公开的 HTTP 或 HTTPS 链接。
Enter both versions, up to 600 words each.|Обе версии до 600 слов каждая.|Ambas versiones, máximo 600 palabras cada una.|Deux versions de 600 mots maximum chacune.|请输入两个版本，各限 600 词。
Choose a subtitle file up to 2 MB.|Выберите субтитры до 2 МБ.|Elige subtítulos de hasta 2 MB.|Sous-titres de 2 Mo maximum.|请选取最大 2 MB 的字幕文件。
Copied.|Скопировано.|Copiado.|Copié.|已复制。
Link copied|Ссылка скопирована|Enlace copiado|Lien copié|链接已复制
Select the result and copy it manually.|Выделите результат и скопируйте вручную.|Selecciona y copia el resultado.|Sélectionnez et copiez le résultat.|请选中结果并手动复制。
Select the text and copy manually.|Выделите и скопируйте текст.|Selecciona y copia el texto.|Sélectionnez et copiez le texte.|请手动复制文字。
Total $|Итого $|Total $|Total $|合计 $
 short| не хватает| faltan| manquants| 不足
 remaining| осталось| disponibles| restants| 剩余
Use positive whole ticket counts and dollar amounts with up to two decimals.|Билеты целые, суммы с точностью до цента.|Billetes enteros e importes con dos decimales como máximo.|Billets entiers et deux décimales au plus.|票数为正整数，金额最多两位小数。
 page(s) · | стр. · | página(s) · | page(s) · | 页 ·\x20
 bytes| байт| bytes| octets| 字节
Within both limits|Оба лимита соблюдены|Dentro de ambos límites|Deux limites respectées|符合两项要求
Exceeds your |Превышен лимит · |Supera el límite de |Limite dépassée · |超出限制 ·\x20
page|страницы|páginas|pages|页数
size|размер|tamaño|taille|大小
 and | и | y | et | 和\x20
 limit||||
Check both limits.|Проверьте ограничения.|Verifica ambos límites.|Vérifiez les deux limites.|请检查两项限制。
Encrypted|Есть шифрование|Cifrado|Chiffré|已加密
No encryption reported|Шифрование не обнаружено|Sin cifrado detectado|Aucun chiffrement détecté|未发现加密
Title · |Название · |Título · |Titre · |标题 ·\x20
Author · |Автор · |Autor · |Auteur · |作者 ·\x20
Created with · |Программа · |Programa · |Logiciel · |创建工具 ·\x20
Starting local OCR…|Запуск OCR…|Iniciando OCR…|Démarrage OCR…|启动 OCR…
Review the text before copying.|Проверьте текст перед копированием.|Revisa antes de copiar.|Relisez avant de copier.|复制前请核对。
No text found. Try a sharper photo.|Текст не найден. Попробуйте более чёткий снимок.|Sin texto. Prueba otra foto.|Aucun texte. Essayez une photo plus nette.|未识别文字，请选更清晰的照片。
Reading locally…|Читаю на устройстве…|Lectura local…|Lecture locale…|本机读取中…
Checked on this device.|Проверено на устройстве.|Verificado en tu dispositivo.|Vérifié sur cet appareil.|已在本机检查。
Choose a one-page PDF for OCR.|Для OCR выберите одностраничный PDF.|Elige un PDF de una página.|Choisissez un PDF d’une page.|请选单页 PDF。
Password-protected PDF. Choose an unlocked copy.|PDF под паролем. Нужна открытая копия.|PDF protegido. Usa una copia sin contraseña.|PDF protégé. Utilisez une copie déverrouillée.|请选择无密码的 PDF。
Could not process this file. Check its format and size, or try the sample.|Проверьте формат и размер или откройте образец.|Verifica el formato y tamaño o prueba el ejemplo.|Vérifiez format et taille ou essayez l’exemple.|请检查文件格式和大小或试用示例。
Check the values above|Проверьте значения|Revisa los valores|Vérifiez les valeurs|请检查数值
 MB| МБ| MB| Mo| MB
Use non-negative amounts and 1 to 365 whole days.|Расход от нуля, от 1 до 365 целых дней.|Cantidades no negativas y de 1 a 365 días.|Valeurs positives ou nulles et 1 à 365 jours.|用量非负，天数为 1 至 365。
 MB over this plan. Consider more data or plan for Wi-Fi.| МБ сверх пакета. Нужен Wi-Fi или больше трафика.| MB de más. Busca wifi o más datos.| Mo en trop. Prévoyez du Wi-Fi ou plus de données.| MB 超额。请考虑 Wi-Fi 或更大套餐。
 MB left out of 1,000 MB.| МБ останется из 1 000 МБ.| MB disponibles de 1.000 MB.| Mo restants sur 1 000 Mo.| MB 剩余，共 1,000 MB。
Check the length|Проверьте длительность|Verifica la duración|Vérifiez la durée|请检查时长
 seconds · | с · | s · | s · | 秒 ·\x20
 five-minute billing block| × 5 мин| × 5 min| × 5 min| × 5 分钟
Use whole minutes and seconds, from 6 seconds to 24 hours.|От 6 секунд до 24 часов, целые значения.|Entre 6 segundos y 24 horas, números enteros.|De 6 secondes à 24 heures, nombres entiers.|请输入整分整秒，6 秒至 24 小时。
Reading the file length…|Определяю длительность…|Leyendo duración…|Lecture de la durée…|读取时长中…
Could not read the file length. Enter it manually.|Укажите длительность вручную.|Introduce la duración manualmente.|Saisissez la durée manuellement.|请手动输入时长。
Duration read locally, rounded up to whole seconds.|Длительность определена на устройстве и округлена вверх до секунды.|Duración local redondeada al segundo superior.|Durée lue localement et arrondie à la seconde supérieure.|本机读取时长，向上取整到秒。
Enter a public HTTPS link without credentials, query parameters or a fragment.|Нужна публичная HTTPS-ссылка без логина, параметров и якоря.|URL HTTPS pública sin credenciales, parámetros ni fragmentos.|Lien HTTPS public sans identifiants, paramètres ni fragment.|请使用无凭据、参数和片段的公开 HTTPS 链接。
Enter a search question.|Введите запрос и проверьте домен.|Escribe la consulta y revisa el dominio.|Saisissez la requête et vérifiez le domaine.|请输入查询并检查域名。
Checking the price…|Уточняю цену…|Consultando precio…|Vérification du prix…|正在询价…
HALOWERK quoted |Цена HALOWERK · |Precio HALOWERK · |Devis HALOWERK · |HALOWERK 报价 ·\x20
 USDC on Base for this page. No payment sent.| USDC в Base за страницу. Оплата не отправлена.| USDC en Base por página. Sin pago.| USDC sur Base pour la page. Aucun paiement.| USDC（Base），未支付。
Could not verify the current quote. Check the provider’s terms before paying.|Не удалось проверить цену. Уточните у поставщика.|Precio sin verificar. Consulta al proveedor.|Prix non vérifié. Consultez le fournisseur.|报价无法核实，请联系服务商。
Add a title, a public HTTPS URL without parameters and your finding.|Введите заголовок, публичную ссылку HTTPS без параметров и вывод.|Añade título, URL HTTPS pública sin parámetros y conclusión.|Ajoutez le titre, une URL HTTPS publique sans paramètres et la conclusion.|请输入标题、不含参数的公开 HTTPS 链接和结论。
 (accessed | (дата обращения | (consulta | (consulté le | (访问日期\x20
Select the command above and copy it manually.|Скопируйте команду вручную.|Copia el comando manualmente.|Copiez la commande manuellement.|请手动复制命令。
Checking prices…|Сверяю цены…|Consultando precios…|Vérification des prix…|正在核价…
One price available|Доступна одна цена|Un precio disponible|Un prix disponible|仅一个报价
Prices unavailable|Цены недоступны|Precios no disponibles|Prix indisponibles|暂无报价
Both plans cost |Оба тарифа по |Ambos planes cuestan |Les deux forfaits coûtent |两个套餐价格均为\x20
 costs | дешевле на | cuesta | coûte | 便宜\x20
 less|| menos| de moins|
Unavailable|Недоступно|No disponible|Indisponible|暂无
 per day| в день| al día| par jour| 每天
Checked |Проверено |Comprobado |Vérifié le |已核对\x20
Refresh to check again.|Обновите цены.|Actualiza los precios.|Actualisez les prix.|请刷新报价。
Checking price…|Запрос цены…|Consultando precio…|Vérification du prix…|正在询价…
Play sample|Воспроизвести|Reproducir|Écouter|播放
Pause sample|Пауза|Pausar|Pause|暂停
Audio unavailable. The transcript below is from the paid test.|Аудио недоступно. Ниже текст оплаченного теста.|Audio no disponible. Texto de la prueba de pago.|Audio indisponible. Texte de l’essai payant.|音频不可用，以下为付费测试文本。
Copied|Скопировано|Copiado|Copié|已复制
Selected|Выбрано|Seleccionado|Sélectionné|已选中
Copy request|Копировать запрос|Copiar solicitud|Copier la requête|复制请求
Copy|Копировать|Copiar|Copier|复制
Speech is Cheap quoted |Цена Speech is Cheap · |Precio Speech is Cheap · |Devis Speech is Cheap · |Speech is Cheap 报价 ·\x20
 USDC on Base| USDC в сети Base| USDC en Base| USDC sur Base| USDC（Base）
Quote expired. Request a fresh quote before paying.|Цена устарела. Обновите до оплаты.|Precio caducado. Actualiza antes de pagar.|Devis expiré. Renouvelez avant le paiement.|报价过期，请在支付前重新询价。
Valid for |Действует ещё |Válido durante |Valable encore |有效期\x20
 seconds. No payment sent.| с. Платёж не отправлен.| s. Sin pago.| s. Aucun paiement.| 秒，尚未支付。
Use a public HTTP or HTTPS link without login details.|Нужна открытая HTTP или HTTPS ссылка без логина.|Enlace HTTP o HTTPS público sin credenciales.|Lien public HTTP ou HTTPS sans identifiants.|请使用不含凭据的公开 HTTP 或 HTTPS 链接。
Getting quote… |Запрос цены… |Consultando… |Demande en cours… |正在询价…\x20
Quote limit reached. Please try again later.|Лимит запросов исчерпан. Попробуйте позже.|Límite alcanzado. Vuelve más tarde.|Limite atteinte. Réessayez plus tard.|已达询价上限，请稍后重试。
Couldn’t get a quote. Check the public link and duration, then try again.|Проверьте публичную ссылку и длительность. Повторите запрос.|Verifica enlace público y duración e inténtalo de nuevo.|Vérifiez le lien public et la durée puis réessayez.|请检查公开链接和时长后重试。
Get free quote |Узнать цену бесплатно |Consultar gratis |Devis gratuit |免费询价\x20
"""

def translate(source,lang):
    for row in MESSAGES.strip('\n').splitlines():
        terms=row.split('|')
        if len(terms)!=5:
            raise ValueError(row)
        for quote in ("'",'"'):
            source=source.replace(quote+terms[0]+quote,json.dumps(terms[LANG.index(lang)],ensure_ascii=False))
    return source.replace("'en-US'",repr(lang)).replace("sec > 300 ? 's' : ''","''")
