import re
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


_COUNT_PATTERN = r"\d+(?:[.,]\d+)?(?:\s*(?:mil|mi|k|m))?"
_METRIC_LABELS = {
    "likes": r"likes?|curtidas?",
    "comments": r"comments?|comentários?",
}


# Converte métricas do Instagram para números inteiros.
def converter_metrica(texto):
    if not texto:
        return 0

    texto = str(texto).lower()
    texto = re.sub(r'\s+', ' ', texto).strip()
    sufixos = {
        "mil": 1_000,
        "mi": 1_000_000,
        "k": 1_000,
        "m": 1_000_000,
    }

    multiplicador = 1
    for sufixo, valor in sufixos.items():
        if texto.endswith(sufixo):
            texto = texto[:-len(sufixo)].strip()
            multiplicador = valor
            break

    if ',' in texto and '.' in texto:
        separador_decimal = ',' if texto.rfind(',') > texto.rfind('.') else '.'
        separador_milhar = '.' if separador_decimal == ',' else ','
        texto = texto.replace(separador_milhar, '')
        texto = texto.replace(separador_decimal, '.')
    elif ',' in texto or '.' in texto:
        separador = ',' if ',' in texto else '.'
        partes = texto.split(separador)
        if len(partes) > 2 or len(partes[-1]) == 3:
            texto = ''.join(partes)
        else:
            texto = texto.replace(separador, '.')

    return int(float(texto) * multiplicador)


def _extrair_metrica_rotulada(textos, metrica):
    rotulo = _METRIC_LABELS[metrica]
    padroes = (
        re.compile(rf"({_COUNT_PATTERN})\s*(?:{rotulo})\b", re.I),
        re.compile(rf"(?:{rotulo})\s*[:\-]?\s*({_COUNT_PATTERN})", re.I),
    )

    for texto in textos:
        for padrao in padroes:
            match = padrao.search(texto or "")
            if match:
                try:
                    return converter_metrica(match.group(1))
                except ValueError:
                    continue

    return None


def _coletar_textos_metricas(driver):
    textos = []

    for elemento in driver.find_elements(
        By.CSS_SELECTOR,
        "meta[property='og:description']"
    ):
        textos.append(elemento.get_attribute("content") or "")

    for elemento in driver.find_elements(
        By.CSS_SELECTOR,
        "main [aria-label], main button, main span"
    ):
        textos.append(elemento.get_attribute("aria-label") or "")
        textos.append(elemento.text or "")

    return textos


def _texto_xpath(driver, xpath):
    try:
        return driver.find_element(By.XPATH, xpath).text
    except NoSuchElementException:
        return None


def _converter_metrica_opcional(texto):
    if not texto:
        return None

    try:
        return converter_metrica(texto)
    except ValueError:
        return None


# Obtém curtidas, comentários e reposts do post aberto.
def obter_metricas_post(driver):
    textos_metricas = _coletar_textos_metricas(driver)
    likes = _extrair_metrica_rotulada(textos_metricas, "likes")
    comments = _extrair_metrica_rotulada(textos_metricas, "comments")

    base_xpath = (
        "//main/div/div[1]/div/div[2]/div/div[3]"
        "/section[1]/div[1]"
    )

    likes_no_layout = None
    try:
        likes_element = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((
                By.XPATH,
                f"{base_xpath}/span[2]"
            ))
        )
        layout_com_likes = True
        likes_no_layout = _converter_metrica_opcional(likes_element.text)
    except TimeoutException:
        layout_com_likes = False

    if likes is None:
        likes = likes_no_layout

    indice_comentarios = 4 if layout_com_likes else 3
    indice_reposts = 5 if layout_com_likes else 4
    span_texts = {
        "comments": _texto_xpath(
            driver,
            f"{base_xpath}/span[{indice_comentarios}]"
        ),
        "reposts": _texto_xpath(
            driver,
            f"{base_xpath}/span[{indice_reposts}]"
        ),
    }

    if comments is None:
        comments = _converter_metrica_opcional(span_texts["comments"])

    reposts = _converter_metrica_opcional(span_texts["reposts"])

    if likes is None:
        print("Curtidas não encontradas no post; salvando 0.")
    if comments is None:
        print("Comentários não encontrados no post; salvando 0.")

    return likes or 0, comments or 0, reposts or 0