<h1 align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/hero-dark.webp">
  <img src="docs/img/hero-light.webp" width="880" alt="Lume80: RGB-подсветка клавиатуры NuPhy WH80 для Linux">
</picture>
</h1>

<p align="center">
  <b>Живая RGB-подсветка для клавиатуры NuPhy WH80 под Linux.</b><br>
  Волны от нажатий, музыка, загрузка процессора и свой цвет для каждой клавиши, 60 кадров в секунду.
</p>

<p align="center">
  <a href="#эффекты"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-ru-1-dark.webp"><img src="docs/img/nav-ru-1-light.webp" height="42" alt="Эффекты"></picture></a>
  <a href="#установка"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-ru-2-dark.webp"><img src="docs/img/nav-ru-2-light.webp" height="42" alt="Установка"></picture></a>
  <a href="#безопасность"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-ru-3-dark.webp"><img src="docs/img/nav-ru-3-light.webp" height="42" alt="Безопасность"></picture></a>
  <a href="#клавиатуры"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-ru-4-dark.webp"><img src="docs/img/nav-ru-4-light.webp" height="42" alt="Клавиатуры"></picture></a>
  <a href="#вопросы"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/nav-ru-5-dark.webp"><img src="docs/img/nav-ru-5-light.webp" height="42" alt="Вопросы"></picture></a>
</p>

<p align="center"><a href="README.md">English</a></p>

## Коротко

- **Рисует компьютер, а не прошивка.** Поэтому на клавишах возможно то, чего нет во встроенных эффектах: спектр музыки, загрузка каждого потока процессора.
- **Клавиатуру нельзя испортить настройкой.** В её постоянную память программа не пишет вообще. Закрыл программу, и через пару секунд вернулась обычная подсветка.
- **Схема в окне показывает правду.** На ней то, что горит на клавишах прямо сейчас, вместе с передней полосой.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/window-ru-dark.webp">
  <img src="docs/img/window-ru-light.webp" width="880" alt="Окно Lume80 со схемой NuPhy WH80, выбором фона, отклика и цветов">
</picture>
</p>

## Эффекты

Фон и отклик выбираются отдельно и сочетаются как угодно.

<table>
  <tr>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-flow.webp" width="190" alt="Течение"><br><b>Течение</b><br>цвета медленно переливаются</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-rain.webp" width="190" alt="Дождь"><br><b>Дождь</b><br>капли падают к пробелу</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-snow.webp" width="190" alt="Снег"><br><b>Снег</b><br>внизу растёт сугроб</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-fire.webp" width="190" alt="Огонь"><br><b>Огонь</b><br>пламя поднимается от пробела</td>
  </tr>
  <tr>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-music.webp" width="190" alt="Музыка"><br><b>Музыка</b><br>басы слева, верха справа</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-load.webp" width="190" alt="Нагрузка"><br><b>Нагрузка</b><br>столбец на поток процессора</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-still.webp" width="190" alt="Ровный"><br><b>Ровный</b><br>переход без движения</td>
    <td width="25%" align="center" valign="top"><img src="docs/img/bg-paint.webp" width="190" alt="Свои цвета"><br><b>Свои цвета</b><br>красишь клавиши мышью</td>
  </tr>
</table>

**Отклик на нажатия.** Его можно и выключить, тогда нажатия с клавиатуры читает только открытая «Проверка клавиш».

<table>
  <tr>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-wave.webp" width="260" alt="Волна"><br><b>Волна</b><br>от клавиши расходится кольцо</td>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-flash.webp" width="260" alt="Вспышка"><br><b>Вспышка</b><br>клавиша вспыхивает и гаснет</td>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-trace.webp" width="260" alt="След"><br><b>След</b><br>клавиши греются и остывают</td>
  </tr>
  <tr>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-pull.webp" width="260" alt="Магнит"><br><b>Магнит</b><br>клавиша стягивает к себе цвета</td>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-sparks.webp" width="260" alt="Искры"><br><b>Искры</b><br>из-под клавиши летят искры</td>
    <td width="33%" align="center" valign="top"><img src="docs/img/re-boost.webp" width="260" alt="Разгон"><br><b>Разгон</b><br>чем быстрее печатаешь, тем жарче</td>
  </tr>
</table>

Цвета: шесть готовых палитр, и любой цвет в них можно заменить своим.

## Тренировка

Клавиатура сама подсказывает, куда нажимать.

- **Печать.** Следующая клавиша светится. Четыре уровня, от домашнего ряда до текста со знаками, на русском и английском. В режиме «Вслепую» клавиатура гаснет и вспыхивает только на ошибке.
- **Поймай клавишу.** Игра на реакцию: успей нажать клавишу, пока она не погасла. Каждая следующая гаснет быстрее.
- **Проверка клавиш.** Нажми все по очереди и увидишь, какие не сработали.

У печати и игры свой личный рейтинг со званиями, рекорд и график последних результатов. Они хранятся только на твоём компьютере.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/train-ru-dark.webp">
  <img src="docs/img/train-ru-light.webp" width="880" alt="Тренировка печати в Lume80: следующая клавиша светится, опечатка вспыхивает красным, в конце новое звание">
</picture>
</p>

## Установка

Скачай пакет для своей системы со [страницы выпуска](https://github.com/BlackBee777/Lume80/releases/latest) и поставь его одной командой:

| Система | Команда в папке с файлом |
|---|---|
| Fedora | `sudo dnf install ./lume80-*.noarch.rpm` |
| Debian 13, Ubuntu 26.04 | `sudo apt install ./lume80_*_all.deb` |
| Arch, CachyOS | `sudo pacman -U lume80-*-any.pkg.tar.zst` |

Подключи WH80 кабелем, поставь переключатель связи в CBL и открой Lume80 из меню приложений. Красный тумблер на схеме зажигает свет.

Каждый пакет ставится и запускается на чистой системе перед выпуском. На настоящей клавиатуре я проверял Fedora 45 с KDE Plasma (Wayland).

Клавиатуры под рукой нет? Посмотри демо: `lume80 --demo`.

<details>
<summary>Без пакета, из исходного кода</summary>
<br>

Нужны Python 3.12, PySide6 6.8 и numpy или новее, для фона «Музыка» ещё программа `parec`.

```bash
git clone https://github.com/BlackBee777/Lume80.git
cd Lume80
./run.py
```

Доступ к клавиатуре нужно разрешить один раз, потом переподключи кабель:

```bash
sudo cp packaging/70-lume80.rules /etc/udev/rules.d/
sudo udevadm control --reload
```

Такая копия умеет обновляться сама, по кнопке в окне. Ярлык в меню включается в настройках.
</details>

## Безопасность

Программа умеет отправлять клавиатуре только пять команд. Остальные она отклоняет ещё до отправки: сброс, калибровку, раскладку, запись в постоянную память, прошивку.

| Команда | Что делает | Меняет что-нибудь? |
|---|---|---|
| `0x03` | читает версию прошивки | нет |
| `0x05` | читает настройки подсветки | нет |
| `0x0A` | читает сохранённые цвета клавиш | нет |
| `0xDE` | читает, что горит сейчас | нет |
| `0xDD` | показывает кадр | только оперативную память, кадр гаснет сам |

- **Незнакомая прошивка.** На ней программа не светит, только читает и говорит об этом.
- **Нажатия.** Читаются только с WH80, ради отклика и проверки клавиш, и нигде не сохраняются. Тренировка записывает только итоги: скорость, точность и дату.
- **Музыка.** Программа слушает то, что играет в наушниках или колонках, а не микрофон. Записи нет.
- **Сеть.** Раз в день программа спрашивает GitHub, вышла ли новая версия, и ничего о тебе не передаёт. Это выключается в настройках. Сама она не обновляется, только по кнопке.

Протокол неофициальный, NuPhy его не публиковала. Пользуешься на свой риск.

## Клавиатуры

| Клавиатура | Состояние |
|---|---|
| NuPhy WH80, прошивка 1.22, кабель | работает, проверено |
| NuPhy WH80, прошивка 1.23, кабель | должна работать, протокол описан как тот же, но я не проверял |
| NuPhy WH80 через донгл 2,4 ГГц или Bluetooth | пока нет |
| Air75 HE, Halo65 HE, Field75 HE | возможно, протокол у них похожий; нужен владелец для проверки |

Есть такая клавиатура и желание помочь? [Напиши в Issues](https://github.com/BlackBee777/Lume80/issues), какая модель и версия прошивки.

## Вопросы

<details>
<summary>Почему тускло?</summary>
<br>
Яркость программы умножается на яркость самой клавиатуры. Прибавь её на клавишах через Fn.
</details>

<details>
<summary>Можно ли управлять передней полосой?</summary>
<br>
Нет. Прошивка оставляет её себе и вживую менять не даёт. На схеме видно её настоящее состояние.
</details>

<details>
<summary>Можно ли держать открытыми NuPhyIO или OpenRGB?</summary>
<br>
Лучше не надо: две программы будут спорить за одну клавиатуру, и свет начнёт мигать.
</details>

<details>
<summary id="доступ">Пишет «Нет доступа к клавиатуре»</summary>
<br>
Переподключи кабель. Если не помогло, поставь правило доступа, как описано в установке из исходного кода.
</details>

<details>
<summary>Клавиши переназначены, и отклик загорается не там</summary>
<br>
Программа узнаёт клавишу по её коду. Если код изменён в самой клавиатуре, отклик пойдёт от места исходной клавиши.
</details>

<details>
<summary>Будет ли версия для Windows или macOS?</summary>
<br>
Пока нет, доступ к клавиатуре написан под Linux. На Windows для WH80 есть <a href="https://github.com/The-DarkMatter/nuphy-rgb">nuphy-rgb</a>.
</details>

## Для разработчиков

Как всё устроено, как добавить эффект и как запускать проверки, описано в [docs/DEVELOPMENT.ru.md](docs/DEVELOPMENT.ru.md).

## Благодарности и лицензия

Протокол WH80 разобрал проект [nuphy-rgb](https://github.com/The-DarkMatter/nuphy-rgb), оттуда же карта светодиодов ([MIT](licenses/nuphy-rgb.txt)). Без него Lume80 не было бы. Код написан вместе с [Claude Code](https://claude.com/claude-code).

Lume80 распространяется по лицензии [GPL-3.0](LICENSE). Программа неофициальная: с NuPhy не связана и ею не одобрена, названия NuPhy и WH80 принадлежат их владельцу.
