import re
from datetime import date
# Пример списка для тестирования. Сверьте с географией проекта.
EXCLUDED = set("донецк|луганск|мариуполь|мелитополь|бердянск|херсон|запорожье|макеевка|горловка|алчевск|геническ|энергодар|новая каховка|лисичанск|северодонецк".split("|"))
STOP = re.compile(r"\b(?:безработн|(?:временно\s+)?не\s+работа(?:[юе]|ющ)|временно\s+не\s+работающ|инвалид|с инвалидностью|младше\s+25|уборщиц|домохозяйк|дворник|(?:работ\w*\s+)?в столовой|столовая\b|доярк|декрет|пенсионер|на пенсии)")

def norm(text):
    return " ".join(str(text or "").casefold().replace("ё","е").split())

def age_of(p):
    birth=str(p.get("birth") or "").strip()
    if birth:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",birth):
            raise ValueError("Дата рождения должна быть в формате ГГГГ-ММ-ДД")
        try: d=date.fromisoformat(birth)
        except ValueError:raise ValueError("Проверьте дату рождения") from None
        now=date.today()
        age=now.year-d.year-((now.month,now.day)<(d.month,d.day))
    else:
        raw=str(p.get("age","")).strip()
        if not raw:return None
        if not raw.isdecimal():raise ValueError("Укажите возраст целым числом")
        age=int(raw)
    if not 0<=age<=120:raise ValueError("Проверьте возраст")
    return age

def evaluate(p,photo=None,*,partial=False):
    reasons=[]
    review=[]
    age=age_of(p)
    if partial and not p.get("sex"):
        if not p.get("matched_name"):review.append("пол")
    elif norm(p.get("sex")) not in {"ж","женский","женщина","female","f","1"}:
        reasons.append("пол не указан как женский")
    if norm(p.get("family")) not in {"","не замужем","не указано"}:
        reasons.append("семейное положение")
    if (not partial or p.get("country")) and norm(p.get("country")) not in {"россия","рф","ru","российская федерация"}:
        reasons.append("страна вне РФ или неизвестна")
    city=re.sub(r"^(?:город\s+|г\.\s*|г\s+)","",norm(p.get("city")).split(",")[0].strip()) if re.match(r"^(?:г\.|г |город )",norm(p.get("city"))) else norm(p.get("city")).split(",")[0].strip()
    if city in EXCLUDED:reasons.append("город исключён")
    elif not city and not partial:reasons.append("город отсутствует или исключён")
    if STOP.search(norm(p.get("job"))):reasons.append("стоп-лист")
    info=["Анкета · "+(str(age) if age is not None else "возраст не указан")]
    if age is None:
        if not partial:review.append("нужен возраст или дата рождения")
    elif not 25<=age<=59:reasons.append("возраст вне 25–59")
    if partial and p.get("matched_name") and not p.get("sex"):info.append("отбор по имени")
    if photo is not None:
        if photo.get("error"):
            info.append(photo["error"])
            review.append("фото не проверено")
        elif photo["faces"]==0:
            info.append("Лицо не найдено. Использован возраст анкеты.")
        elif photo["faces"]!=1:
            review.append("на снимке несколько лиц")
        else:
            estimate=round(photo["age"])
            info.append(f"Оценка по фото · около {estimate} лет")
            if age is not None and ((25<=estimate<=59)!=(25<=age<=59) or abs(estimate-age)>=10):
                review.append("возраст по фото расходится с анкетой")
    else:info.append("Фото не выбрано")
    if reasons:info.append("Не пройдены проверки · "+", ".join(reasons))
    if review:info.append("Уточнить · "+", ".join(review))
    status="Не подходит" if reasons else ("Проверить вручную" if review else "Подходит")
    return status,"\n".join(info)
