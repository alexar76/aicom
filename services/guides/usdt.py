"""Paying for a travel eSIM in USDT: the plan price and the network fee added up, shop by shop.

The page carries its own data: usdt_data.py reads the shops and the networks, this file writes the five language
editions from that. On the host both run after prices.py, so the numbers in the HTML are the ones the script counts with.
  python3 usdt.py <folder>    read everything again and rewrite usdt.json and the five pages in the folder
"""
from html import escape
import json
from pathlib import Path
import sys

from catalogue import LANG, text
from usdt_data import ADDRESS, COUNTRY, NETWORKS, address, collect

KEY = 'pay-with-usdt'
ROUTE = 'esim/' + KEY
HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / 'usdt-20261224.json'
LABEL = dict(tron='TRON (TRC-20)', ethereum='Ethereum (ERC-20)', bnb='BNB Chain (BEP-20)', arbitrum='Arbitrum',
             polygon='Polygon', solana='Solana')
# What each shop says about itself, read 2026-12-24. min: the smallest order a network takes there, in cents.
# others: it takes USDT on networks we do not measure (Optimism, TON…).
# setup and top: a one-time charge and the smallest top-up of a shop that sells a balance instead of plans.
SHOPS = dict(
    cryptorefills=dict(name='Cryptorefills', by='Big Dream Ventures B.V.', nets=NETWORKS, min=dict(ethereum=10500), others=True,
                       rules='https://www.cryptorefills.com/en/terms-of-service'),
    esimwithcrypto=dict(name='eSIMwithCrypto', by='eSIMGoat LLC', nets=('tron', 'ethereum'),
                        rules='https://esimwithcrypto.com/refunds/'),
    cypher=dict(name='Cypher eSIM', by='LTD Cypher', nets=('tron', 'bnb', 'arbitrum', 'solana'),
                rules='https://cypheresim.com/refunds'),
    buyukesim=dict(name='BuyUKeSIM', by='', nets=('tron', 'ethereum', 'bnb'), rules='https://buyukesim.com/en/refund/'),
    roamzy=dict(name='Roamzy', by='', nets=('tron', 'bnb', 'arbitrum', 'polygon', 'solana'), top=2000, setup=0, others=True,
                rules='https://roamzy.io/legal/terms'),
    anonesim=dict(name='Anon eSIM', by='', nets=('tron', 'ethereum'), top=500, setup=500,
                  rules='https://anonesim.io/terms'))
POPULAR = 'turkey thailand japan usa uk france spain italy vietnam indonesia india china'.split()

COPY = {}
for line in """
title|Buy an eSIM with USDT: total price with the network fee|eSIM за USDT: полная цена с комиссией сети|Comprar una eSIM con USDT: precio total con la comisión de red|Acheter une eSIM en USDT : prix total avec les frais de réseau|用 USDT 购买 eSIM：含网络手续费的总价
lead|Sending USDT over TRON costs about {tron}: on a $5 eSIM that is {share}% on top. Over {cheap} it costs under a cent. Choose a country and compare full prices.|Перевод USDT в сети TRON стоит около {tron}: к eSIM за $5 это ещё {share} %. В сети {cheap} — меньше цента. Выберите страну и сравните полные цены.|Enviar USDT por TRON cuesta unos {tron}: en una eSIM de $5 es un {share} % más. Por {cheap}, menos de un centavo. Elige un país y compara precios totales.|Un envoi d’USDT sur TRON coûte environ {tron} : pour une eSIM à $5, c’est {share} % de plus. Sur {cheap}, moins d’un centime. Choisissez un pays et comparez les prix totaux.|通过 TRON 转 USDT 约需 {tron}：对 5 美元的 eSIM 来说相当于加价 {share}%。通过 {cheap} 不到 1 美分。选择国家，比较总价。
now|Sending USDT right now|Перевод USDT сейчас стоит|Enviar USDT ahora cuesta|Envoyer des USDT maintenant|当前 USDT 转账费用
measured|Measured on|Замер|Medido el|Mesuré le|测量时间
gb|Data, GB|Трафик, ГБ|Datos, GB|Données, Go|流量（GB）
days|Trip days|Дней в поездке|Días de viaje|Durée en jours|旅行天数
where|Where is your USDT?|Где лежат ваши USDT?|¿Dónde tienes tus USDT?|Où sont vos USDT ?|你的 USDT 在哪里？
any|I can use any network|Могу отправить в любой сети|Puedo usar cualquier red|N’importe quel réseau|任意网络都可以
exchange|On an exchange|На бирже|En un exchange|Sur une plateforme d’échange|在交易所
withdraw|Exchange withdrawal fee, USDT|Комиссия биржи за вывод, USDT|Comisión de retiro del exchange, USDT|Frais de retrait de la plateforme, USDT|交易所提币手续费（USDT）
withdrawNote|Look it up on the withdrawal screen: each exchange sets its own.|Её показывает биржа на экране вывода, у каждой она своя.|La verás en la pantalla de retiro: cada exchange fija la suya.|Elle s’affiche sur l’écran de retrait ; chaque plateforme fixe la sienne.|请在提币页面查看，各交易所标准不同。
best|Lowest total|Самая низкая полная цена|Total más bajo|Total le plus bas|最低总价
plan|plan|тариф|plan|forfait|套餐
fee|transfer|перевод|envío|envoi|转账
via|over|в сети|por|sur|通过
tronSame|The same order over TRON|Тот же заказ через TRON|El mismo pedido por TRON|La même commande sur TRON|同一订单走 TRON
newAddress|more if the shop’s address has never held USDT|больше, если на адресе магазина ещё не было USDT|más si la dirección de la tienda nunca ha tenido USDT|de plus si l’adresse de la boutique n’a jamais reçu d’USDT|若商家地址从未持有 USDT，还需多付
noPlan|No plan there covers this trip|Нет тарифа на такую поездку|Ningún plan cubre este viaje|Aucun forfait ne couvre ce voyage|没有适合该行程的套餐
noCountry|No price for this country|Нет цены для этой страны|Sin precio para este país|Pas de prix pour ce pays|没有该国家的价格
noNetwork|Does not take USDT on this network|Не принимает USDT в этой сети|No acepta USDT en esta red|N’accepte pas l’USDT sur ce réseau|不支持该网络的 USDT
tooSmall|Order too small for this network there|Заказ слишком мал для этой сети|Pedido demasiado pequeño para esta red|Commande trop petite pour ce réseau|订单金额低于该网络最低限额
left|stays on your balance|останется на балансе|queda en tu saldo|reste sur votre solde|留在余额中
setup|includes a one-time setup fee of|включая разовую плату за подключение|incluye un alta única de|dont des frais d’activation uniques de|含一次性开通费
card|Paying by card instead|Если платить картой|Si pagas con tarjeta|En payant par carte|改用银行卡支付
ad|The card links carry our source label, and ModelMarket may earn a commission at Atli. The shops that take USDT pay us nothing.|Ссылки на оплату картой помечены как наши, за покупку у Atli ModelMarket может получить комиссию. Магазины с оплатой в USDT нам ничего не платят.|Los enlaces de pago con tarjeta nos identifican como origen y Atli puede pagarnos una comisión. Las tiendas que aceptan USDT no nos pagan nada.|Les liens par carte nous identifient comme source et Atli peut nous verser une commission. Les boutiques qui acceptent l’USDT ne nous paient rien.|银行卡链接会标明来源，ModelMarket 可能从 Atli 获得佣金。接受 USDT 的商家不向我们付费。
open|Open shop|Открыть магазин|Abrir tienda|Ouvrir la boutique|打开商家
terms|Conditions|Условия|Condiciones|Conditions|条款
rules|Shop’s own rules|Правила магазина|Normas de la tienda|Règles de la boutique|商家规则原文
read|Price read|Цена снята|Precio leído el|Prix relevé le|价格读取时间
others|and others|и другие|y otras|et d’autres|等
networks|Networks for USDT|Сети для USDT|Redes para USDT|Réseaux pour l’USDT|USDT 网络
needs|What it asks for|Что спросит|Qué te pide|Ce qu’elle demande|需要提供
refunds|Refunds|Возврат|Reembolsos|Remboursement|退款
shop|Shop|Магазин|Tienda|Boutique|商家
needs-cryptorefills|An email. ID only above its spending limits. On Ethereum it takes orders from about $100.|Email. Документы — только сверх лимитов на сумму. В Ethereum принимает заказы примерно от $100.|Un correo. Documento solo por encima de sus límites. En Ethereum acepta pedidos desde unos $100.|Un e-mail. Pièce d’identité seulement au-delà de ses plafonds. Sur Ethereum, commandes à partir d’environ $100.|邮箱。仅超过消费限额时需要证件。以太坊网络约 100 美元起。
needs-esimwithcrypto|Nothing. It gives you a 16-digit account number; email is optional.|Ничего. Выдаст номер счёта из 16 цифр, email по желанию.|Nada. Te da un número de cuenta de 16 cifras; el correo es opcional.|Rien. Elle donne un numéro de compte à 16 chiffres ; e-mail facultatif.|无需资料。提供 16 位账户号，邮箱可选。
needs-cypher|Nothing. The QR code appears on the page, so save it.|Ничего. QR-код появится на странице — сохраните его.|Nada. El código QR aparece en la página: guárdalo.|Rien. Le QR code s’affiche sur la page : enregistrez-le.|无需资料。二维码显示在页面上，请保存。
needs-buyukesim|Nothing. Email is optional.|Ничего. Email по желанию.|Nada. El correo es opcional.|Rien. E-mail facultatif.|无需资料。邮箱可选。
needs-roamzy|Google or Telegram sign-in. Top-up from 20 USDT, paid by the megabyte.|Вход через Google или Telegram. Пополнение от 20 USDT, оплата за мегабайты.|Acceso con Google o Telegram. Recarga desde 20 USDT, pago por megabyte.|Connexion Google ou Telegram. Recharge dès 20 USDT, paiement au mégaoctet.|需用 Google 或 Telegram 登录。最低充值 20 USDT，按兆字节计费。
needs-anonesim|Nothing. Credit from $5 plus a one-time $5 setup.|Ничего. Баланс от $5 и разовые $5 за подключение.|Nada. Saldo desde $5 más $5 de alta única.|Rien. Crédit dès $5 plus $5 d’activation unique.|无需资料。余额 5 美元起，另收一次性开通费 5 美元。
refund-cryptorefills|For a failed order, in the coin you paid with. It may offer a 60-day coupon instead; you can decline.|За несостоявшийся заказ — в той же монете. Могут предложить купон на 60 дней, от него можно отказаться.|Si el pedido falla, en la misma moneda. Puede ofrecer un cupón de 60 días; puedes rechazarlo.|Si la commande échoue, dans la même crypto. Un bon de 60 jours peut être proposé ; vous pouvez refuser.|订单失败时以原币种退款。可能提供 60 天优惠券，你可以拒绝。
refund-esimwithcrypto|Only to your shop balance, and only if the eSIM was not installed. Nothing goes back to the wallet.|Только на баланс в магазине и только если eSIM не установлена. На кошелёк не возвращают.|Solo al saldo de la tienda y si la eSIM no se instaló. Nada vuelve a tu monedero.|Uniquement sur le solde de la boutique, si l’eSIM n’a pas été installée. Rien ne revient au portefeuille.|仅退至商家余额，且 eSIM 未安装。不会退回钱包。
refund-cypher|If the eSIM fails: a new one within 24 hours or your money back in the same coin.|Если eSIM не работает: новая за 24 часа или деньги назад в той же монете.|Si la eSIM falla: otra en 24 horas o tu dinero en la misma moneda.|Si l’eSIM ne marche pas : une autre sous 24 h ou remboursement dans la même crypto.|若 eSIM 无法使用：24 小时内更换，或以原币种退款。
refund-buyukesim|In the coin you paid with if the eSIM was not installed. After that, only if it does not work.|В той же монете, если eSIM не установлена. После установки — только если не работает.|En la misma moneda si no se instaló. Después, solo si no funciona.|Dans la même crypto si elle n’a pas été installée. Ensuite, seulement si elle ne marche pas.|未安装时以原币种退款。安装后仅在无法使用时退款。
refund-roamzy|The unused balance on request, minus the network fee.|Неизрасходованный баланс по запросу, минус комиссия сети.|El saldo sin usar, si lo pides, menos la comisión de red.|Le solde non utilisé sur demande, moins les frais de réseau.|可申请退还未用余额，扣除网络费。
refund-anonesim|Unused credit within 14 days, minus the processor’s fee.|Неизрасходованный баланс в течение 14 дней, минус комиссия платёжной системы.|El saldo sin usar durante 14 días, menos la comisión del procesador.|Le crédit non utilisé sous 14 jours, moins les frais du prestataire.|14 天内可退未用余额，扣除支付处理费。
tableTitle|5 GB for a week, by country|5 ГБ на неделю по странам|5 GB para una semana, por país|5 Go pour une semaine, par pays|各国 5 GB、一周行程
country|Country|Страна|País|Pays|国家
cheapest|Cheapest network|Самая дешёвая сеть|Red más barata|Réseau le moins cher|最便宜的网络
overTron|Over TRON|Через TRON|Por TRON|Sur TRON|通过 TRON
tableNote|Lowest total among the shops above: plan plus transfer. The plan may last longer than a week.|Самая низкая полная цена среди этих магазинов: тариф плюс перевод. Тариф может действовать дольше недели.|El total más bajo entre estas tiendas: plan más envío. El plan puede durar más de una semana.|Le total le plus bas parmi ces boutiques : forfait plus envoi. Le forfait peut durer plus d’une semaine.|以上商家中的最低总价：套餐加转账费。套餐有效期可能超过一周。
beforeTitle|Before you send|Перед переводом|Antes de enviar|Avant d’envoyer|转账之前
before1|Match the network|Проверьте сеть|Usa la red correcta|Vérifiez le réseau|核对网络
before1Text|Pick the same network in the shop and in your wallet. USDT sent over the wrong network may be lost.|Выберите одну и ту же сеть в магазине и в кошельке. USDT, отправленные не в той сети, можно потерять.|Elige la misma red en la tienda y en tu monedero. Los USDT enviados por otra red pueden perderse.|Choisissez le même réseau dans la boutique et dans votre portefeuille. Des USDT envoyés sur le mauvais réseau peuvent être perdus.|商家与钱包须选择同一网络。发错网络的 USDT 可能无法找回。
before2|Send the full amount|Отправьте всю сумму|Envía el importe completo|Envoyez le montant exact|足额发送
before2Text|Exchanges may take their fee out of the transfer. Check that the shop will receive exactly what it asked for.|Биржа может вычесть комиссию из перевода. Проверьте, что магазин получит ровно столько, сколько просил.|El exchange puede descontar su comisión del envío. Comprueba que la tienda reciba justo lo que pide.|Une plateforme peut déduire ses frais de l’envoi. Vérifiez que la boutique recevra exactement la somme demandée.|交易所可能从转账中扣除手续费。请确认商家收到的金额与要求一致。
before3|On TRON, buy once|На TRON покупайте один раз|En TRON, compra una vez|Sur TRON, achetez en une fois|使用 TRON 时一次买齐
before3Text|TRON charges per transfer, not per dollar. Buy enough data for the whole trip and you pay that fee once. A wallet with staked TRX pays less.|TRON берёт плату за перевод, а не за сумму. Купите трафик сразу на всю поездку — и заплатите её один раз. Если в кошельке застейканы TRX, перевод дешевле.|TRON cobra por envío, no por importe. Compra datos para todo el viaje y pagarás esa comisión una sola vez. Con TRX en staking pagas menos.|TRON facture l’envoi, pas le montant. Prenez assez de données pour tout le séjour et vous ne paierez ces frais qu’une fois. Avec des TRX mis en staking, vous payez moins.|TRON 按笔收费，与金额无关。一次买够整趟行程的流量，只需付一次手续费。钱包若质押了 TRX，费用更低。
before4|Check your phone|Проверьте телефон|Comprueba tu teléfono|Vérifiez votre téléphone|检查手机
before4Text|It must support eSIM and be unlocked. A crypto payment cannot be reversed by a bank.|Он должен поддерживать eSIM и не быть привязан к оператору. Банк не отменит платёж в криптовалюте.|Debe admitir eSIM y estar libre. Ningún banco puede anular un pago en cripto.|Il doit accepter l’eSIM et être débloqué. Aucune banque n’annule un paiement en crypto.|手机须支持 eSIM 且未锁定运营商。银行无法撤销加密货币付款。
howTitle|How we count|Как мы считаем|Cómo calculamos|Notre calcul|计算方法
how1|Plan prices come from the shops’ public pages twice a day. We take the cheapest plan with enough data and days; unlimited plans are left out because their speed drops.|Цены тарифов снимаем с открытых страниц магазинов дважды в день. Берём самый дешёвый тариф, где хватает и трафика, и дней. Безлимитные не учитываем: скорость на них падает.|Leemos los precios en las páginas públicas de las tiendas dos veces al día. Tomamos el plan más barato con datos y días suficientes; los ilimitados quedan fuera porque reducen la velocidad.|Les prix viennent des pages publiques des boutiques, deux fois par jour. Nous prenons le forfait le moins cher qui couvre les données et la durée ; les illimités sont exclus car leur débit baisse.|套餐价格每天两次取自商家公开页面。我们选择流量和天数都足够的最便宜套餐；无限流量套餐会降速，因此不计入。
how2|The transfer cost is the median of recent USDT transfers in each network. For TRON we count a wallet without staked TRX: {trx1} TRX, or {trx2} TRX when the recipient’s address has never held USDT.|Стоимость перевода — медиана по недавним переводам USDT в каждой сети. Для TRON считаем кошелёк без застейканных TRX: {trx1} TRX, а если на адресе получателя ещё не было USDT, то {trx2} TRX.|El coste de envío es la mediana de transferencias recientes de USDT en cada red. En TRON contamos un monedero sin TRX en staking: {trx1} TRX, o {trx2} TRX si el destinatario nunca ha tenido USDT.|Le coût d’envoi est la médiane des transferts d’USDT récents sur chaque réseau. Pour TRON, nous comptons un portefeuille sans TRX en staking : {trx1} TRX, ou {trx2} TRX si l’adresse n’a jamais reçu d’USDT.|转账费用取各网络近期 USDT 转账的中位数。TRON 按未质押 TRX 的钱包计算：{trx1} TRX；若收款地址从未持有 USDT，则为 {trx2} TRX。
how3|We have not bought from these shops. The conditions are as the shops state them, read on 24 December 2026. Bitrefill and CryptoeSIM also take USDT; they are not in the table because we could not read their full price lists.|Мы не покупали в этих магазинах. Условия — с их страниц, прочитаны 24 декабря 2026 года. USDT принимают также Bitrefill и CryptoeSIM. Их нет в таблице: полные списки цен прочитать не удалось.|No hemos comprado en estas tiendas. Las condiciones son las que publican, leídas el 24 de diciembre de 2026. Bitrefill y CryptoeSIM también aceptan USDT; no están en la tabla porque no pudimos leer sus listas completas.|Nous n’avons rien acheté dans ces boutiques. Les conditions sont celles qu’elles publient, lues le 24 décembre 2026. Bitrefill et CryptoeSIM acceptent aussi l’USDT ; elles sont absentes du tableau car nous n’avons pas pu lire leurs tarifs complets.|我们没有在这些商家实际购买。条款摘自其网站，读取日期为 2026 年 12 月 24 日。Bitrefill 与 CryptoeSIM 也接受 USDT；因无法读取完整价目表，未列入表格。
more|Card prices by country|Цены при оплате картой по странам|Precios con tarjeta por país|Prix par carte, par pays|各国银行卡价格
""".strip().splitlines():
    key, *values = line.split('|')
    if len(values) != len(LANG) or key in COPY:
        raise ValueError(key)
    COPY[key] = values
SCRIPT = ('best plan fee via tronSame newAddress noPlan noCountry noNetwork tooSmall left setup card open terms rules '
          'read needs refunds').split()


def quote(data, shop, slug, gb, days, network):
    """(total in cents, pay, fee, network, plan) for one shop, or the reason there is none. usdt.js counts the same."""
    info, row = SHOPS[shop], data['shops'].get(shop, {}).get(slug)
    if not row:
        return 'noCountry'
    if isinstance(row[0], int):
        pay, plan = max(info['top'], -(-row[0] * gb // 1)) + info['setup'], None
    else:
        fits = [p for p in row[0] if p[0] >= gb and p[1] >= days]
        if not fits:
            return 'noPlan'
        plan = min(fits, key=lambda p: (p[2], -p[0], -p[1]))
        pay = plan[2]
    nets = [n for n in info['nets'] if n in data['fees'] and network in ('any', n)]
    if not nets:
        return 'noNetwork'
    nets = [n for n in nets if pay >= info.get('min', {}).get(n, 0)]
    if not nets:
        return 'tooSmall'
    net = min(nets, key=lambda n: data['fees'][n]['usd'])
    fee = data['fees'][net]['usd'] * 100
    return pay + fee, pay, fee, net, plan


def cheapest(data, slug, gb, days, network):
    offers = [(quote(data, s, slug, gb, days, network), s) for s in SHOPS]
    offers = [o for o in offers if not isinstance(o[0], str)]
    return min(offers, key=lambda o: o[0][0]) if offers else None


def money(amount, lang):
    """An amount in cents. Below one cent there is nothing to round to."""
    out = '<$0.01' if 0 < amount < .95 else f'${amount / 100:.2f}'
    return out.replace('.', ',') if lang == 'fr' else out


def cards(plans):
    """Card prices of one country (prices.country_plans) as [GB, days, seller, cents, link]."""
    return [[p['gb'], p['days'], s, p[s]['cents'], p[s]['url']] for p in plans['plans'] for s in ('tutu', 'atli') if s in p]


def page(lang, shell, data, card):
    i = LANG.index(lang)
    raw = lambda k: COPY[k][i]
    t = lambda k: escape(raw(k))
    usd = lambda c: escape(money(c, lang))
    fees = {n: data['fees'][n] for n in NETWORKS if n in data['fees']}
    order = sorted(fees, key=lambda n: -fees[n]['usd'])
    top = fees[order[0]]['usd']
    bars = ''.join(f'<li><span>{LABEL[n]}</span><b>{usd(fees[n]["usd"] * 100)}</b>'
                   f'<svg viewBox="0 0 100 4" preserveAspectRatio="none" aria-hidden="true"><rect width="{max(.6, fees[n]["usd"] / top * 100):.1f}" height="4"/></svg></li>'
                   for n in order)
    stamp = lambda s: f'<time datetime="{s[:10]}T{s[11:16]}:00Z">{s}</time>'
    side = f'<div class="usdt-fees"><small>{t("now")}</small><ul>{bars}</ul><small>{t("measured")} {stamp(min(f["at"] for f in fees.values()))}</small></div>'
    # The lead says "under a cent": name the network most shops take for which that is true today.
    cheap = next(n for n in ('bnb', 'solana', 'arbitrum', 'polygon') if n in fees and fees[n]['usd'] < .0095)
    lead = raw('lead').format(tron=money(fees['tron']['usd'] * 100, lang), share=round(fees['tron']['usd'] / 5 * 100), cheap=LABEL[cheap].split(' (')[0])
    options = ''.join(f'<option value="{s}"{" selected" if s == "turkey" else ""}>{n}</option>'
                      for n, s in sorted((text(lang, s), s) for s in COUNTRY))
    where = f'<option value="any">{t("any")}</option>' + ''.join(f'<option value="{n}">{LABEL[n]}</option>' for n in fees) \
        + f'<option value="exchange">{t("exchange")}</option>'
    sizes = ''.join(f'<option{" selected" if g == 5 else ""}>{g}</option>' for g in (1, 3, 5, 10, 20))
    rows = ''
    for slug in POPULAR:
        a, b = (cheapest(data, slug, 5, 7, n) for n in ('any', 'tron'))
        if a and b:
            cell = lambda o: f'<td><b>{usd(o[0][0])}</b><small>{SHOPS[o[1]]["name"]} · {LABEL[o[0][3]].split(" (")[0]}</small></td>'
            rows += f'<tr><th scope="row"><a href="#{slug}" data-country="{slug}">{text(lang, slug)}</a></th>{cell(a)}{cell(b)}</tr>'
    shops = ''.join(
        f'<tr><th scope="row">{v["name"]}{"<small>" + escape(v["by"]) + "</small>" if v["by"] else ""}</th>'
        f'<td data-label="{t("networks")}">{", ".join(LABEL[n].split(" (")[0] for n in v["nets"])}{" " + t("others") if v.get("others") else ""}</td><td data-label="{t("needs")}">{t("needs-" + s)}</td>'
        f'<td data-label="{t("refunds")}">{t("refund-" + s)} <a href="{v["rules"]}" rel="nofollow noopener">{t("rules")} ↗</a></td></tr>'
        for s, v in SHOPS.items())
    before = ''.join(f'<li><h3>{t(f"before{n}")}</h3><p>{t(f"before{n}Text")}</p></li>' for n in (1, 2, 3, 4))
    trx = [str(x).replace('.', ',') if lang in ('ru', 'es', 'fr') else str(x) for x in fees['tron']['trx']]
    state = dict(lang=lang, fees={n: [f['usd'], f['high']] for n, f in fees.items()}, prices=data['shops'], cards=card,
                 label=LABEL, address=ADDRESS, text={k: raw(k) for k in SCRIPT}, days=text(lang, 'days'), gb=text(lang, 'gb'),
                 shops={s: dict(name=v['name'], nets=v['nets'], min=v.get('min', {}), top=v.get('top', 0), setup=v.get('setup', 0),
                                rules=v['rules'], needs=raw('needs-' + s), refund=raw('refund-' + s)) for s, v in SHOPS.items()})
    blob = json.dumps(state, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    body = f"""<section class="tool usdt-tool"><form id="usdtForm" class="usdt-form">
<label>{text(lang, 'choose')}<select id="usdtCountry">{options}</select></label>
<label>{t('gb')}<select id="usdtGb">{sizes}</select></label>
<label>{t('days')}<input id="usdtDays" type="number" min="1" max="180" value="7" inputmode="numeric"></label>
<label>{t('where')}<select id="usdtNet">{where}</select></label>
<label id="usdtFeeBox" hidden>{t('withdraw')}<input id="usdtFee" type="number" min="0" max="100" step="0.01" value="1" inputmode="decimal"><small>{t('withdrawNote')}</small></label></form>
<div class="result usdt-best" aria-live="polite"><small>{t('best')}</small><strong id="usdtTotal">—</strong><span id="usdtWhy"></span><span id="usdtTron"></span></div>
<ol id="usdtList" class="usdt-list"></ol>
<p id="usdtCards" class="usdt-cards" hidden></p><p class="usdt-ad">{t('ad')}</p></section>
<h2 class="more">{t('beforeTitle')}</h2><ol class="usdt-before">{before}</ol>
<section class="usdt-block"><h2>{t('tableTitle')}</h2><table class="usdt-table"><thead><tr><th>{t('country')}</th><th>{t('cheapest')}</th><th>{t('overTron')}</th></tr></thead><tbody>{rows}</tbody></table>
<small>{t('tableNote')} {stamp(data['checked'])}</small></section>
<section class="usdt-block"><h2>{t('terms')}</h2><table class="usdt-table usdt-shops"><thead><tr><th>{t('shop')}</th><th>{t('networks')}</th><th>{t('needs')}</th><th>{t('refunds')}</th></tr></thead><tbody>{shops}</tbody></table></section>
<section class="usdt-block usdt-how"><h2>{t('howTitle')}</h2><p>{t('how1')}</p><p>{t('how2').format(trx1=trx[0], trx2=trx[1])}</p><p>{t('how3')}</p>
<p><a href="/services{'' if lang == 'en' else '/' + lang}/esim">{t('more')} →</a></p></section>
<script type="application/json" id="usdtData">{blob}</script>"""
    html = shell(lang, ROUTE, 'travel', raw('title'), lead, body, hero_side=side)
    html = html.replace('/services/travel/preview.png', '/services/' + ROUTE + '/preview.png')
    return html.replace('</head>', '<link rel="stylesheet" href="/services/usdt.css"><script defer src="/services/usdt.js"></script></head>', 1)


def name(lang):
    return ('' if lang == 'en' else lang + '-') + 'usdt.html'


def refresh(out):
    from portal import shell
    from structured import mark
    store = out / 'usdt.json'
    data, failed = collect(json.loads(store.read_text()) if store.exists() else {})
    if len(data['fees']) < 4 or 'tron' not in data['fees'] or sum(map(bool, data['shops'].values())) < 3:
        raise SystemExit('too little could be read: ' + ', '.join(failed))
    card = {s: cards(json.loads((out / (s + '.json')).read_text())) for s in COUNTRY if (out / (s + '.json')).exists()}
    files = {'usdt.json': json.dumps(data, separators=(',', ':')), **{name(l): mark(page(l, shell, data, card)) for l in LANG}}
    for file, body in files.items():
        temp = (out / file).with_suffix('.next')
        temp.write_text(body, encoding='utf-8')
        temp.replace(out / file)
    print(data['checked'], {n: len(r) for n, r in data['shops'].items()}, 'not read:', failed or 'nothing')


if __name__ == '__main__':
    refresh(Path(sys.argv[1]))
