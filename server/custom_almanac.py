
import calendar
import requests

from datetime import datetime, date
from zoneinfo import ZoneInfo
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from lunar_python import Solar

W, H = 1072, 1448
S = W / 758

BG = 255
FG = 25

SERIF = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


@lru_cache(maxsize=128)
def font(size, sans=False):
    return ImageFont.truetype(
        SANS if sans else SERIF,
        round(size * S),
        index=2
    )


def render(output="/output/dashboard.png"):

    now = datetime.now(ZoneInfo("Asia/Shanghai"))

    lunar = Solar.fromYmdHms(
        now.year, now.month, now.day,
        now.hour, now.minute, now.second
    ).getLunar()

    img = Image.new("L", (W, H), BG)
    draw = ImageDraw.Draw(img)

    def pos(x, y):
        return (round(x*S), round(y*S))

    def text(x, y, value, size=22,
             align="left", color=FG,
             sans=False, max_width=None):

        value = str(value)
        f = font(size, sans)

        while max_width and (
            draw.textlength(value, font=f) > max_width*S
        ) and size > 10:
            size -= 1
            f = font(size, sans)

        width = draw.textlength(value, font=f)

        if align == "right":
            x -= width/S
        elif align == "center":
            x -= width/S/2

        draw.text(
            pos(x, y), value,
            font=f, fill=color, anchor="lt"
        )

    def line(y):
        draw.line(
            [pos(43, y), pos(715, y)],
            fill=FG, width=max(1, round(1.4*S))
        )

    def rect(x1, y1, x2, y2,
             fill=None, outline=None, width=1):
        draw.rectangle(
            [pos(x1, y1), pos(x2, y2)],
            fill=fill, outline=outline,
            width=max(1, round(width*S))
        )

    weekdays = "一二三四五六日"
    week = weekdays[now.weekday()]

    # 01. Double border
    rect(17, 17, 741, 1007, outline=FG, width=1.5)
    rect(23, 23, 735, 1001, outline=100)

    # 02. Header
    text(43, 47,
         f"{lunar.getYearInGanZhi()}年 · 肖{lunar.getYearShengXiao()}",
         19)

    text(379, 40, "黄　历", 37, "center")
    text(715, 47, f"公元 {now.year} 年", 19, "right")

    line(87)

    # 03. Large Gregorian date
    text(40, 99, f"{now.day:02d}", 139, sans=True)

    text(715, 111,
         f"{now.year} 年 {now.month:02d} 月",
         32, "right")

    text(715, 153, f"星期{week}", 28, "right")

    text(715, 190,
         f"{lunar.getDayInGanZhi()}日 · {lunar.getDayNaYin()}",
         21, "right")

    line(238)

    # 04. Lunar date and solar terms
    text(
        43, 249,
        f"农历 {lunar.getMonthInChinese()}月{lunar.getDayInChinese()}",
        29
    )

    ganzhi = (
        f"{lunar.getYearInGanZhi()}年 "
        f"{lunar.getMonthInGanZhi()}月 "
        f"{lunar.getDayInGanZhi()}日"
    )

    text(715, 253, ganzhi, 21, "right")

    next_term = lunar.getNextJieQi()
    term_date = next_term.getSolar()

    term = lunar.getJieQi() or "节气"

    text(
        43, 292,
        f"{term}　下一节 {next_term.getName()}　"
        f"{term_date.getMonth()}月{term_date.getDay()}日",
        20
    )

    line(325)

    # 05. Yi and Ji
    def activities(x, label, items):

        rect(x, 336, x+62, 378, fill=FG)
        text(x+31, 342, label, 28, "center", BG)

        items = items[:6]

        for i in range(0, len(items), 2):
            row = "　".join(items[i:i+2])

            text(
                x+78, 344+(i//2)*30,
                row, 24, max_width=242
            )

    activities(43, "宜", lunar.getDayYi())
    activities(391, "忌", lunar.getDayJi())

    text(43, 438,
         f"值星　{lunar.getZhiXing()}日", 21)

    text(
        391, 438,
        f"冲　{lunar.getDayChong()}（{lunar.getDayChongShengXiao()}）"
        f" · 煞{lunar.getDaySha()}",
        21
    )

    line(466)

    # 06. Pengzu taboos
    text(
        43, 480,
        f"彭祖百忌　{lunar.getPengZuGan()}　{lunar.getPengZuZhi()}",
        19, max_width=672
    )

    line(509)

    # 07. Traditional Chinese hour
    hour_index = ((now.hour+1)//2) % 12
    start = (hour_index*2-1) % 24
    end = (start+2) % 24

    text(43, 522, f"{lunar.getTimeZhi()}时", 44)

    text(
        225, 534,
        f"{start:02d}:00 – {end:02d}:00", 31
    )

    line(578)

    # 08. Guangzhou weather
    response = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": 23.1291,
            "longitude": 113.2644,
            "timezone": "Asia/Shanghai",
            "forecast_days": 4,
            "current": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "apparent_temperature,"
                "weather_code,"
                "wind_speed_10m"
            ),
            "hourly": "precipitation_probability",
            "daily": (
                "weather_code,"
                "temperature_2m_max,"
                "temperature_2m_min,"
                "precipitation_probability_max"
            )
        },
        timeout=30
    )

    response.raise_for_status()
    weather = response.json()
    c = weather["current"]
    d = weather["daily"]

    def description(code):

        if code == 0:
            return "晴"
        if code == 1:
            return "少云"
        if code == 2:
            return "多云"
        if code == 3:
            return "阴"
        if code in (45, 48):
            return "雾"
        if code in (51, 53, 55, 56, 57):
            return "毛毛雨"
        if code in (61, 66, 80):
            return "小雨"
        if code in (63, 81):
            return "中雨"
        if code in (65, 67, 82):
            return "大雨"
        if code in (71, 73, 75, 77, 85, 86):
            return "雪"
        if code in (95, 96, 99):
            return "雷雨"
        return "未知"

    def num(value):
        return "--" if value is None else str(round(value))

    hourly = weather["hourly"]
    hour_key = c["time"][:13] + ":00"

    rain = None

    if hour_key in hourly["time"]:
        index = hourly["time"].index(hour_key)
        rain = hourly["precipitation_probability"][index]

    text(43, 592,
         f"{num(c['temperature_2m'])}°", 54)

    text(155, 606,
         description(c["weather_code"]), 31)

    text(
        715, 604,
        f"广州 · 体感 {num(c['apparent_temperature'])}°",
        20, "right"
    )

    weather_info = (
        f"今日 {num(d['temperature_2m_max'][0])}°"
        f" / {num(d['temperature_2m_min'][0])}°　"
        f"湿度 {num(c['relative_humidity_2m'])}%　"
        f"风 {num(c['wind_speed_10m'])} km/h　"
        f"降水 {num(rain)}%"
    )

    text(43, 646, weather_info, 19, max_width=672)

    # Next three days
    for i in range(1, 4):

        x = 43+(i-1)*230
        day = date.fromisoformat(d["time"][i])
        wd = weekdays[day.weekday()]

        text(
            x, 677,
            f"周{wd}　{description(d['weather_code'][i])}",
            21
        )

        forecast = (
            f"{num(d['temperature_2m_max'][i])}° / "
            f"{num(d['temperature_2m_min'][i])}°　"
            f"降水 {num(d['precipitation_probability_max'][i])}%"
        )

        text(x, 703, forecast, 18, max_width=218)

    line(732)

    # 09. Full monthly calendar
    text(43, 743, f"{now.month} 月", 21)

    for i, wd in enumerate("日一二三四五六"):
        text(89+i*97, 768, wd, 19, "center")

    weeks = calendar.Calendar(
        firstweekday=6
    ).monthdayscalendar(now.year, now.month)

    row_h = 200 / len(weeks)

    for row, days in enumerate(weeks):
        for col, day in enumerate(days):

            if day == 0:
                continue

            x = 89 + col*97
            y = 790 + row*row_h

            day_lunar = Solar.fromYmd(
                now.year, now.month, day
            ).getLunar()

            sub = (
                day_lunar.getJieQi()
                or day_lunar.getDayInChinese()
            )

            if day_lunar.getDay() == 1:
                sub = (
                    day_lunar.getJieQi()
                    or day_lunar.getMonthInChinese()+"月"
                )

            color = FG

            if day == now.day:
                rect(
                    x-44, y-1,
                    x+44, y+row_h-2,
                    fill=FG
                )
                color = BG

            text(x, y+2, day, 20, "center", color)

            text(
                x, y+22, sub, 14,
                "center", color, max_width=88
            )

    # 10. Save Kindle-compatible PNG
    img.save(output)
    print("Custom almanac generated:", output)


if __name__ == "__main__":
    render()
