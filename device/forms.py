"""The phone setup page and its form handling (pure)."""
import settings


def unquote(text):
    raw, out, i = text.replace("+", " ").encode(), bytearray(), 0
    while i < len(raw):
        if raw[i:i + 1] == b"%" and i + 2 < len(raw):
            try:
                out.append(int(raw[i + 1:i + 3], 16))
                i += 3
                continue
            except ValueError:
                pass
        out.append(raw[i])
        i += 1
    return out.decode("utf-8")


def parse_form(body):
    fields = {}
    for pair in body.split("&"):
        key, _, value = pair.partition("=")
        if key:
            fields[unquote(key)] = unquote(value)
    return fields


def escape(text):
    for old, new in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;")):
        text = text.replace(old, new)
    return text


def apply(config, fields):
    """Apply a submitted form. Returns an error message, or '' on success."""
    ssid = fields.get("ssid", "")
    password = fields.get("password", "")
    if ssid:
        if password and len(password) < 8:
            return "Wi-Fi passwords need at least 8 characters."
        known = [n for n in config["networks"] if n["ssid"] == ssid]
        if not password and known:
            password = known[0]["password"]
        settings.add_network(config, ssid, password)
    if not config["networks"]:
        return "Choose a Wi-Fi network."
    city = fields.get("city", "").strip()
    if city != config["city"]:
        config["city"], config["place"] = city, None
    if fields.get("units") in ("metric", "imperial"):
        config["units"] = fields["units"]
    try:
        config["brightness"] = min(100, max(10, int(fields["brightness"]))) / 100
    except (KeyError, ValueError):
        pass
    return ""


def page(config, ssids, error=""):
    options = "".join('<option value="%s">' % escape(s) for s in ssids)
    units = "".join('<option value="%s"%s>%s</option>' % (v, " selected" if v == config["units"] else "", t)
                    for v, t in (("metric", "Celsius"), ("imperial", "Fahrenheit")))
    return """<!DOCTYPE html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Presto setup</title><style>body{font:17px system-ui;max-width:26em;margin:auto;padding:1em}
input,select,button{font:inherit;width:100%%;box-sizing:border-box;padding:.6em;margin:.3em 0 1em}
p.e{color:#b00}</style><h1>Presto setup</h1><p class=e>%s</p><form method=post action=/save>
<label>Wi-Fi network<input name=ssid list=s placeholder="Leave empty to keep saved networks"></label>
<datalist id=s>%s</datalist><label>Password<input name=password type=password></label>
<label>Town or city for weather<input name=city value="%s" placeholder="Town, country code"></label>
<label>Temperature<select name=units>%s</select></label>
<label>Screen brightness (10-100)<input name=brightness type=number min=10 max=100 value=%d></label>
<button>Save and restart</button></form>""" % (escape(error), options, escape(config["city"]), units,
                                                round(config["brightness"] * 100))
