"""`/pricing`: what is free on this hub, what a call costs, how to pay, and the limits.

Every number was already public, spread over the manifest, `/start`, `/llms.txt` and the price
list, and a first-time visitor had to join them up (a directory that rates APIs found no pricing
page and scored access as unclear, December 2026). The page types no number of its own: it asks
the same functions the manifest and the limiters ask, so it cannot promise terms the hub does not
keep, and another operator's hub shows that operator's terms.

The per-network cap on free calls is left out, as in `sandbox_trials.trial_policy`: publishing an
abuse control only tells an abuser its shape.
"""

from __future__ import annotations

import html
import os
from collections.abc import Iterable
from typing import Any

LANGS = {"en": "EN", "ru": "RU", "es": "ES", "fr": "FR", "zh": "中文"}

_CSS = """
<style>
  .pricing { max-width: 900px; margin: 0 auto; }
  .pricing .langs { margin: 24px 0 20px; }
  .pricing h1 { margin-bottom: 8px; }
  .pricing .card { margin-top: 18px; }
  .pricing .card p, .pricing .card li { font-size: 15px; color: var(--muted); line-height: 1.6; }
  .pricing ul { margin: 6px 0 0 20px; }
  .pricing td { overflow-wrap: anywhere; }
  .pricing td.num { white-space: nowrap; color: var(--cyan); }
</style>
"""

COPY: dict[str, dict[str, str]] = {
    "en": {
        "title": "Prices and limits",
        "lead": "What is free on this hub, what a call costs, and how many calls you can make. The page is filled "
                "from the hub's own settings.",
        "free_h": "Free",
        "free_catalogue": "Searching the catalogue, reading prices and checking the hub's status: no key, no account.",
        "free_trial": "{n} calls {window} without a key or a wallet. Each one returns a signed receipt. A refused call "
                      "does not use up the allowance.",
        "free_excluded": "Not in the free calls, because each one costs us money to run: {list}.",
        "free_checks": "The check pages for people",
        "free_none": "This hub gives no free calls.",
        "w_hourly": "an hour", "w_daily": "a day", "w_weekly": "a week", "w_lifetime": "in total",
        "paid_h": "Paid calls",
        "paid_range": "Every capability has its own price, set by whoever provides it. {n} are listed now; paid ones "
                      "cost from ${low} to ${high} a call, and half of them cost ${mid} or less.",
        "paid_none": "Nothing is listed for sale now.",
        "paid_fee": "A capability routed to another hub may carry a routing fee of {fee}%. The price list shows the "
                    "price with the fee as routed_price_usd.",
        "paid_list": "Full price list (signed JSON)",
        "direct_h": "Calls paid one at a time over x402, no account",
        "direct_p": "Send the request, read the price in the 402 answer, sign the payment, repeat the request.",
        "th_call": "Call", "th_price": "Price",
        "external_h": "Services paid straight to their provider",
        "external_p": "Some listed services, such as transcription or a US carrier check, are sold by other companies. "
                      "You pay the provider; this hub takes no payment. The provider's quote is the price.",
        "external_list": "List with prices (JSON)",
        "pay_h": "Ways to pay",
        "pay_key": "API key with a prepaid balance. No email. Create it on the start page.",
        "pay_grant": "A new key opens with up to ${grant} of credit while the hub's daily budget for it lasts.",
        "pay_topup": "Top up in {asset}: from ${low} to ${high} at a time, up to ${day} in 24 hours. Unused credit is "
                     "not refunded automatically.",
        "pay_x402": "x402: one signed USDC payment per call, straight to the seller's address.",
        "pay_channel": "A payment channel, for a series of calls.",
        "limits_h": "Limits",
        "limit_rate": "{n} calls a minute from one network address. Over that the answer is 429 rate_limited; wait a "
                      "minute.",
        "limit_trial": "When the free calls are used up the answer is {code} trial_quota_exhausted.",
        "limit_signup": "{n} new keys an hour from one network address.",
        "machine_h": "For agents",
        "machine_p": "The same terms are machine-readable: free_trial and payment_rails in the discovery manifest.",
    },
    "ru": {
        "title": "Цены и лимиты",
        "lead": "Что на этом хабе бесплатно, сколько стоит вызов и сколько вызовов можно сделать. Страница заполняется "
                "из настроек самого хаба.",
        "free_h": "Бесплатно",
        "free_catalogue": "Поиск по каталогу, просмотр цен и проверка состояния хаба: без ключа и регистрации.",
        "free_trial": "Вызовов без ключа и кошелька: {n} {window}. На каждый приходит подписанная квитанция. Отклонённый "
                      "вызов лимит не расходует.",
        "free_excluded": "Не входят в бесплатные, потому что каждый такой вызов стоит нам денег: {list}.",
        "free_checks": "Страницы проверок для людей",
        "free_none": "Бесплатных вызовов на этом хабе нет.",
        "w_hourly": "в час", "w_daily": "в сутки", "w_weekly": "в неделю", "w_lifetime": "всего",
        "paid_h": "Платные вызовы",
        "paid_range": "У каждой услуги своя цена, её назначает поставщик. Сейчас в списке {n}; платные стоят от ${low} "
                      "до ${high} за вызов, половина из них не дороже ${mid}.",
        "paid_none": "Сейчас в продаже ничего нет.",
        "paid_fee": "Если вызов уходит на другой хаб, к цене может добавиться комиссия {fee}%. Цена с комиссией указана "
                    "в прайс-листе в поле routed_price_usd.",
        "paid_list": "Полный прайс-лист (подписанный JSON)",
        "direct_h": "Разовая оплата вызова через x402, без регистрации",
        "direct_p": "Отправьте запрос, прочитайте цену в ответе 402, подпишите платёж и повторите запрос.",
        "th_call": "Вызов", "th_price": "Цена",
        "external_h": "Услуги с оплатой напрямую поставщику",
        "external_p": "Некоторые услуги из списка, например расшифровку аудио или проверку перевозчика в США, продают "
                      "другие компании. Вы платите поставщику, хаб денег не берёт. Цену называет поставщик.",
        "external_list": "Список с ценами (JSON)",
        "pay_h": "Как платить",
        "pay_key": "Ключ API с предоплаченным балансом. Без почты. Создаётся на странице «Старт».",
        "pay_grant": "На новом ключе сразу до ${grant}, пока не исчерпан дневной бюджет хаба на это.",
        "pay_topup": "Пополнение в {asset}: от ${low} до ${high} за раз, до ${day} за 24 часа. Неиспользованный остаток "
                     "автоматически не возвращается.",
        "pay_x402": "x402: один подписанный платёж USDC за вызов, сразу на адрес продавца.",
        "pay_channel": "Платёжный канал для серии вызовов.",
        "limits_h": "Лимиты",
        "limit_rate": "Вызовов в минуту с одного сетевого адреса: {n}. Сверх этого приходит ответ 429 rate_limited; "
                      "подождите минуту.",
        "limit_trial": "Когда бесплатные вызовы закончились, приходит ответ {code} trial_quota_exhausted.",
        "limit_signup": "Новых ключей в час с одного сетевого адреса: {n}.",
        "machine_h": "Для агентов",
        "machine_p": "Те же условия в машинном виде: поля free_trial и payment_rails в манифесте.",
    },
    "es": {
        "title": "Precios y límites",
        "lead": "Qué es gratis en este hub, cuánto cuesta una llamada y cuántas puedes hacer. La página se rellena con "
                "los ajustes del propio hub.",
        "free_h": "Gratis",
        "free_catalogue": "Buscar en el catálogo, consultar precios y ver el estado del hub: sin clave ni cuenta.",
        "free_trial": "{n} llamadas {window} sin clave ni monedero. Cada una devuelve un recibo firmado. Una llamada "
                      "rechazada no consume el cupo.",
        "free_excluded": "No entran en las gratuitas, porque cada una nos cuesta dinero: {list}.",
        "free_checks": "Las páginas de comprobación para personas",
        "free_none": "Este hub no ofrece llamadas gratuitas.",
        "w_hourly": "por hora", "w_daily": "al día", "w_weekly": "a la semana", "w_lifetime": "en total",
        "paid_h": "Llamadas de pago",
        "paid_range": "Cada capacidad tiene su precio, fijado por quien la ofrece. Ahora hay {n} en la lista; las de pago "
                      "cuestan de ${low} a ${high} por llamada, y la mitad cuesta ${mid} o menos.",
        "paid_none": "Ahora no hay nada a la venta.",
        "paid_fee": "Una llamada enviada a otro hub puede llevar una comisión del {fee}%. La lista de precios muestra el "
                    "precio con comisión en routed_price_usd.",
        "paid_list": "Lista de precios completa (JSON firmado)",
        "direct_h": "Pago por llamada con x402, sin cuenta",
        "direct_p": "Envía la petición, lee el precio en la respuesta 402, firma el pago y repite la petición.",
        "th_call": "Llamada", "th_price": "Precio",
        "external_h": "Servicios que se pagan directamente al proveedor",
        "external_p": "Algunos servicios de la lista, como la transcripción o la consulta de transportistas de EE. UU., "
                      "los venden otras empresas. Pagas al proveedor; este hub no cobra nada. El precio es el que indica "
                      "el proveedor.",
        "external_list": "Lista con precios (JSON)",
        "pay_h": "Formas de pago",
        "pay_key": "Clave de API con saldo prepago. Sin correo. Se crea en la página de inicio.",
        "pay_grant": "Una clave nueva empieza con hasta ${grant} de crédito mientras quede presupuesto diario del hub.",
        "pay_topup": "Recarga en {asset}: de ${low} a ${high} cada vez, hasta ${day} en 24 horas. El crédito no usado no "
                     "se devuelve automáticamente.",
        "pay_x402": "x402: un pago firmado en USDC por llamada, directo a la dirección del vendedor.",
        "pay_channel": "Un canal de pago, para una serie de llamadas.",
        "limits_h": "Límites",
        "limit_rate": "{n} llamadas por minuto desde una misma dirección de red. Por encima, la respuesta es 429 "
                      "rate_limited; espera un minuto.",
        "limit_trial": "Cuando se agotan las llamadas gratuitas, la respuesta es {code} trial_quota_exhausted.",
        "limit_signup": "{n} claves nuevas por hora desde una misma dirección de red.",
        "machine_h": "Para agentes",
        "machine_p": "Las mismas condiciones en formato legible por máquina: free_trial y payment_rails en el manifiesto.",
    },
    "fr": {
        "title": "Prix et limites",
        "lead": "Ce qui est gratuit sur ce hub, ce que coûte un appel et combien vous pouvez en faire. La page est "
                "remplie à partir des réglages du hub lui-même.",
        "free_h": "Gratuit",
        "free_catalogue": "Chercher dans le catalogue, lire les prix et vérifier l'état du hub : sans clé ni compte.",
        "free_trial": "{n} appels {window} sans clé ni portefeuille. Chacun renvoie un reçu signé. Un appel refusé "
                      "n'entame pas le quota.",
        "free_excluded": "Hors des appels gratuits, car chacun nous coûte de l'argent : {list}.",
        "free_checks": "Les pages de vérification pour les personnes",
        "free_none": "Ce hub n'offre pas d'appels gratuits.",
        "w_hourly": "par heure", "w_daily": "par jour", "w_weekly": "par semaine", "w_lifetime": "au total",
        "paid_h": "Appels payants",
        "paid_range": "Chaque capacité a son prix, fixé par son fournisseur. La liste en compte {n} ; les payantes "
                      "coûtent de ${low} à ${high} par appel, et la moitié coûte ${mid} ou moins.",
        "paid_none": "Rien n'est en vente pour le moment.",
        "paid_fee": "Un appel transmis à un autre hub peut porter des frais de {fee} %. La liste des prix indique le "
                    "prix avec frais dans routed_price_usd.",
        "paid_list": "Liste complète des prix (JSON signé)",
        "direct_h": "Appels payés un par un avec x402, sans compte",
        "direct_p": "Envoyez la requête, lisez le prix dans la réponse 402, signez le paiement, renvoyez la requête.",
        "th_call": "Appel", "th_price": "Prix",
        "external_h": "Services payés directement au fournisseur",
        "external_p": "Certains services de la liste, comme la transcription ou la vérification d'un transporteur "
                      "américain, sont vendus par d'autres entreprises. Vous payez le fournisseur ; ce hub n'encaisse "
                      "rien. Le prix est celui du devis du fournisseur.",
        "external_list": "Liste avec les prix (JSON)",
        "pay_h": "Moyens de paiement",
        "pay_key": "Clé d'API avec solde prépayé. Sans e-mail. Elle se crée sur la page de démarrage.",
        "pay_grant": "Une nouvelle clé reçoit jusqu'à ${grant} de crédit, dans la limite du budget quotidien du hub.",
        "pay_topup": "Recharge en {asset} : de ${low} à ${high} à la fois, jusqu'à ${day} en 24 heures. Le crédit "
                     "inutilisé n'est pas remboursé automatiquement.",
        "pay_x402": "x402 : un paiement USDC signé par appel, directement à l'adresse du vendeur.",
        "pay_channel": "Un canal de paiement, pour une série d'appels.",
        "limits_h": "Limites",
        "limit_rate": "{n} appels par minute depuis une même adresse réseau. Au-delà, la réponse est 429 rate_limited ; "
                      "attendez une minute.",
        "limit_trial": "Quand les appels gratuits sont épuisés, la réponse est {code} trial_quota_exhausted.",
        "limit_signup": "{n} nouvelles clés par heure depuis une même adresse réseau.",
        "machine_h": "Pour les agents",
        "machine_p": "Les mêmes conditions, lisibles par machine : free_trial et payment_rails dans le manifeste.",
    },
    "zh": {
        "title": "价格与限制",
        "lead": "本 hub 上哪些免费、一次调用多少钱、可以调用多少次。页面内容取自 hub 自身的设置。",
        "free_h": "免费",
        "free_catalogue": "搜索目录、查看价格、检查 hub 状态：无需密钥或账户。",
        "free_trial": "无需密钥和钱包即可调用 {n} 次（{window}）。每次都返回签名收据。被拒绝的调用不占用额度。",
        "free_excluded": "以下能力不在免费范围内，因为每次运行都有实际成本：{list}。",
        "free_checks": "面向用户的检查页面",
        "free_none": "本 hub 不提供免费调用。",
        "w_hourly": "每小时", "w_daily": "每天", "w_weekly": "每周", "w_lifetime": "总计",
        "paid_h": "付费调用",
        "paid_range": "每项能力的价格由提供方决定。目前列出 {n} 项；付费项每次 ${low} 至 ${high}，其中一半不超过 ${mid}。",
        "paid_none": "目前没有在售项目。",
        "paid_fee": "转发到其他 hub 的调用可能加收 {fee}% 的路由费。价目表中的 routed_price_usd 为含费价格。",
        "paid_list": "完整价目表（签名 JSON）",
        "direct_h": "通过 x402 按次付费，无需账户",
        "direct_p": "发送请求，从 402 响应中读取价格，签署付款，然后重新发送请求。",
        "th_call": "调用", "th_price": "价格",
        "external_h": "直接向提供方付款的服务",
        "external_p": "目录中的部分服务（如音频转写、美国承运人查询）由其他公司出售。您直接向提供方付款，本 hub 不收款。"
                      "价格以提供方报价为准。",
        "external_list": "服务及价格列表（JSON）",
        "pay_h": "付款方式",
        "pay_key": "带预付余额的 API 密钥。无需邮箱。在开始页面创建。",
        "pay_grant": "新密钥附带最多 ${grant} 的额度，以 hub 当日预算为限。",
        "pay_topup": "用 {asset} 充值：每次 ${low} 至 ${high}，24 小时内最多 ${day}。未使用的余额不会自动退还。",
        "pay_x402": "x402：每次调用签署一笔 USDC 付款，直接付到卖方地址。",
        "pay_channel": "支付通道，适合连续多次调用。",
        "limits_h": "限制",
        "limit_rate": "同一网络地址每分钟最多 {n} 次调用。超出后返回 429 rate_limited，请等待一分钟。",
        "limit_trial": "免费调用用完后返回 {code} trial_quota_exhausted。",
        "limit_signup": "同一网络地址每小时最多创建 {n} 个新密钥。",
        "machine_h": "供代理使用",
        "machine_p": "同样的条款也有机器可读版本：发现清单中的 free_trial 与 payment_rails。",
    },
}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _usd(value: float) -> str:
    """0.002 -> 0.002, 5 -> 5, 0.05 -> 0.05: no rounding away of small prices, no trailing zeros."""
    return f"{float(value):.6f}".rstrip("0").rstrip(".") or "0"


def direct_routes(document: dict[str, Any]) -> list[tuple[str, str, str]]:
    """(method, path, price in USD) of every fixed-price x402 route the hub's own OpenAPI document lists."""
    found = []
    for path, item in (document.get("paths") or {}).items():
        for method, op in item.items() if isinstance(item, dict) else ():
            info = op.get("x-payment-info") if isinstance(op, dict) else None
            price = info.get("price") if isinstance(info, dict) else None
            if not isinstance(price, dict) or price.get("mode") != "fixed" or price.get("currency") != "USD":
                continue
            try:
                found.append((method.upper(), str(path), _usd(float(price["amount"]))))
            except (KeyError, TypeError, ValueError):
                continue
    return sorted(found, key=lambda r: (float(r[2]), r[1]))


def render(*, lang: str, prices: Iterable[float], routing_fee_bps: int, trial: dict[str, Any],
           rails: dict[str, Any], routes: list[tuple[str, str, str]], reference: bool) -> str:
    """The page with the shell markers ``theme.apply_shell`` fills in.

    ``rails`` holds what this hub accepts: ``grant_usd`` (None without keys), ``topup`` (the manifest's
    block), ``channel`` (bool). ``reference`` is modelmarket.dev itself, whose /tools/ pages and direct
    offers another operator's hub does not have.
    """
    lang = lang if lang in COPY else "en"
    t = COPY[lang]

    def e(value: Any) -> str:
        return html.escape(str(value), quote=True)

    def items(lines: list[str]) -> str:
        return "<ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>"

    def card(anchor: str, heading: str, body: str) -> str:
        return f'<section class="card" id="{anchor}"><h2 class="section-title">{e(heading)}</h2>{body}</section>'

    switcher = "".join(
        f'<a class="btn btn-ghost" href="/pricing{"" if code == "en" else "?lang=" + code}" lang="{code}"'
        + (' aria-current="page"' if code == lang else "") + f">{label}</a>" for code, label in LANGS.items())

    free = [e(t["free_catalogue"])]
    if trial.get("enabled"):
        window = t.get("w_" + str(trial.get("quota_window")), t["w_lifetime"])
        free.append(e(t["free_trial"].format(n=trial["max_invokes_per_visitor"], window=window)))
        if trial.get("excluded_capabilities"):
            free.append(e(t["free_excluded"].format(list=", ".join(trial["excluded_capabilities"]))))
    else:
        free.append(e(t["free_none"]))
    if reference:
        free.append(f'<a href="/tools/">{e(t["free_checks"])}</a>')

    prices = [float(p or 0) for p in prices]
    charged = sorted(p for p in prices if p > 0)
    if charged:
        paid = "<p>" + e(t["paid_range"].format(
            n=len(prices), low=_usd(charged[0]), high=_usd(charged[-1]), mid=_usd(charged[(len(charged) - 1) // 2]),
        )) + "</p>"
        if routing_fee_bps > 0:
            paid += "<p>" + e(t["paid_fee"].format(fee=_usd(routing_fee_bps / 100))) + "</p>"
    else:
        paid = f'<p>{e(t["paid_none"])}</p>'
    paid += f'<p><a href="/ai-market/v2/prices">{e(t["paid_list"])}</a></p>'

    direct = ""
    if routes:
        rows = "".join(f'<tr><td>{e(m)} {e(p)}</td><td class="num">${e(usd)}</td></tr>' for m, p, usd in routes)
        direct = card("x402", t["direct_h"], f'<p>{e(t["direct_p"])}</p><div class="table-wrap"><table><thead><tr>'
                      f'<th>{e(t["th_call"])}</th><th>{e(t["th_price"])}</th></tr></thead><tbody>{rows}</tbody>'
                      "</table></div>")
    external = card("providers", t["external_h"], f'<p>{e(t["external_p"])}</p><p>'
                    f'<a href="/ai-market/v2/external-services">{e(t["external_list"])}</a></p>') if reference else ""

    pay, topup = [], rails.get("topup") or {}
    if rails.get("grant_usd") is not None:
        pay.append(f'{e(t["pay_key"])} <a href="/start">/start</a>')
        if rails["grant_usd"] > 0:
            pay.append(e(t["pay_grant"].format(grant=_usd(rails["grant_usd"]))))
        if topup.get("enabled"):
            pay.append(e(t["pay_topup"].format(asset=topup["asset"], low=_usd(topup["min_usd"]),
                                               high=_usd(topup["max_usd"]), day=_usd(topup["daily_usd"]))))
    pay.append(e(t["pay_x402"]))
    if rails.get("channel"):
        pay.append(e(t["pay_channel"]))

    limits = []
    rate = _env_int("AIMARKET_INVOKE_RATE_PER_MIN", 60)
    if rate > 0:
        limits.append(e(t["limit_rate"].format(n=rate)))
    if trial.get("enabled"):
        limits.append(e(t["limit_trial"].format(code=trial["exhausted_status"])))
    signups = _env_int("AIMARKET_CREDITS_SIGNUPS_PER_HOUR", 5)
    if rails.get("grant_usd") is not None and signups > 0:
        limits.append(e(t["limit_signup"].format(n=signups)))

    # Every value above is escaped by e(); the rest is this module's own markup.
    return (
        f'<!DOCTYPE html><html lang="{lang}"><head><!--HEAD-->{_CSS}</head><body><!--BACKDROP--><!--NAV-->'
        f'<main class="shell"><div class="pricing"><div class="btn-row langs" role="navigation" aria-label="Language">{switcher}</div>'
        f'<h1>{e(t["title"])}</h1><p class="section-note">{e(t["lead"])}</p>'
        + card("free", t["free_h"], items(free)) + card("paid", t["paid_h"], paid) + direct + external
        + card("pay", t["pay_h"], items(pay)) + (card("limits", t["limits_h"], items(limits)) if limits else "")
        + card("agents", t["machine_h"], f'<p>{e(t["machine_p"])} '
               '<a href="/.well-known/ai-market.json">/.well-known/ai-market.json</a></p>')
        + "</div></main><!--FOOTER--></body></html>"
    )
