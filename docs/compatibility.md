# Совместимость и подготовка

[← На главную](../README.md) · [Проверка системы](#подготовка-системы) · [Зависимости](#зависимости-из-ubuntu) · [Загрузка ISO](#официальный-образ) · [Выбор способа](#выбор-способа-установки)

Начните здесь для обоих способов установки. В конце у вас будут два проверенных пакета и сохранённые сведения об исходном состоянии системы.

## Поддержка производителя

В [описании продукта](https://www.securitycode.ru/products/skzi-kontinent-ap/) и [примечаниях к выпуску Linux, стр. 3](https://www.securitycode.ru/upload/iblock/278/736vgyblu992fanrjtgbifzv9q3wp0ey/Continent-AP%20-%20Release%20Notes%20Linux.pdf) указаны Ubuntu 14.04 и 18.04. Ubuntu 26.04 в перечень не входит. Успешный локальный тест не подтверждает официальную поддержку или соответствие требованиям сертифицированной эксплуатации.

Проверенная сборка на сайте обозначена как **4.1.0.478**, в пакете Debian — **4.1.0-478**. Другие сборки, исполнения, архитектуры и обновление уже установленного клиента не проверялись.

## Что проверено

| Среда | Результат |
| --- | --- |
| Ubuntu Desktop 26.04.1 LTS, amd64, ядро `7.0.0-56-generic`, GNOME, Wayland и XWayland | Установка КС1, запуск `cts.service`, процесс `ctsd`, контроль целостности и открытие обычного окна клиента. Перезагрузку на этом компьютере не проверяли. |
| Ubuntu 26.04.1 LTS Minimal Cloud, amd64, ядро `7.0.0-48-generic` | В двух отдельных снимках проверены ручная и автоматическая установка, запуск службы, целостность, повторная загрузка ОС и удаление. Повторный запуск установщика прошёл без изменений. Проверена очистка шести оставшихся ссылок и ярлыков. |

<details>
<summary>Какие проверки проводились в виртуальной машине</summary>

Виртуальная машина работала без сети и рабочего стола. Пакеты Ubuntu для неё подготовлены по подписанным индексам, два DEB переданы с локального диска. Вместо сетевого обновления индексов использован проверенный кэш. Загрузка и извлечение из ISO проверены отдельно. Ввод пароля `sudo` и восстановление всей системы из снимка в этот тест не входили. Полный проход на чистой Ubuntu Desktop не проверялся.

</details>

## Подготовка системы

- **Система** — чистая Ubuntu 26.04 LTS для amd64 с рабочим столом, systemd и поддержкой PPP и TUN в ядре.
- **Доступ** — обычная учётная запись с правом `sudo`, доступ к репозиториям Ubuntu и сайту производителя.
- **Процессор и память** — ориентируйтесь на требования рабочего стола Ubuntu.
- **Диск** — производитель указывает 300 МБ для программы. Для ISO, пакетов и временных файлов оставьте не менее 3 ГБ. При раздельных разделах проверьте место в домашнем каталоге, `/var/tmp` и `/usr`. Установщик проверяет, что в `/usr` свободно не менее 650 МиБ.

Прочитайте [руководство производителя для Linux, стр. 7–8 и 12–14](https://www.securitycode.ru/upload/iblock/2dc/6lwpcrxiv2okgmm0l38nrzfu5td1fwgn/Continent-AP%20-%20Operation%20Guide%20Linux.pdf), включая ограничения по службам удалённого управления. Убедитесь, что условия использования вам подходят. Создайте снимок системы или резервную копию, из которой умеете восстанавливать данные.

> ⚠️ **Изменения в системе**
>
> Пакет добавляет службу и автозапуск клиента. При установке он меняет настройку аварийных дампов, временно расширяет доступ к смарт-картам через polkit и может изменить настройки драйвера CCID.
>
> Оба способа рассчитаны на систему без драйвера CCID, файла `/etc/sysctl.conf` и правила `cts.rules`. После установки команды из руководства убирают созданные пакетом файл и ссылку, только если содержимое файла и цель ссылки совпали с ожидаемыми. Если даже временные изменения недопустимы, используйте отдельную тестовую машину.

Откройте терминал сочетанием **Ctrl+Alt+T**. Блоки команд рассчитаны на Bash. Копируйте каждый блок целиком. Только команды с `sudo` требуют прав администратора. При вводе пароля терминал не показывает символов.

### Версия Ubuntu и устройства

```bash
. /etc/os-release
printf '%s %s\n' "$ID" "$VERSION_ID"
dpkg --print-architecture
uname -r
df -h "$HOME" /var/tmp /usr
dpkg --audit
ls -l /dev/ppp /dev/net/tun
modprobe -n ppp_synctty
```

Ожидаются `ubuntu 26.04`, `amd64`, оба устройства и отсутствие ошибок. `dpkg --audit` на исправной системе ничего не выводит. `modprobe -n` только проверяет возможность загрузки модуля.

### Проверка существующих настроек

Проверьте, что нет старой установки, существующих настроек и обработчиков смарт-карт. Этот блок ничего не меняет.

```bash
for p in cts libegl1-mesa pcscd libccid; do
    dpkg-query -W -f='${Package} ${db:Status-Abbrev}\n' "$p" 2>/dev/null | awk '$2 != "un"'
done
if pgrep -x ctsd >/dev/null; then echo 'Уже работает ctsd'; fi
for f in "$HOME/.cts" /etc/cts /usr/share/cts /usr/share/AppRun /var/log/custom \
    /var/log/cts.log /etc/sysctl.conf /usr/share/polkit-1/rules.d/cts.rules \
    /etc/prelink.conf.d/cts.conf /usr/sbin/pcscd /run/pcscd/pcscd.comm \
    /{ctsg,ctsicg,ctsdiagnosticsg}-ch \
    /etc/{pam.d,security/console.apps}/{ctsg,ctsicg,ctsdiagnosticsg}-ch \
    /usr/share/applications/{ctsg,ctsicg,ctsdiagnosticsg}-{ch,pk}.desktop \
    /usr/share/polkit-1/actions/ru.securitycode.pkexec.{ctsg,ctsicg,ctsdiagnosticsg}.policy \
    /usr/share/polkit-1/rules.d/00-{ctsg,ctsicg,ctsdiagnosticsg}-pk.rules \
    /usr/share/{autostart,gnome/autostart}/{cts,ctsg}.desktop \
    /etc/systemd/system/{,multi-user.target.wants/}cts.service; do
    if [[ -e $f || -L $f ]]; then printf 'Уже есть %s\n' "$f"; fi
done
for d in /usr/lib* /opt/secretnet/lib*; do
    if [[ -d $d ]]; then find "$d" -path '*/ifd-ccid.bundle/Contents/*/Info.plist' -o -path '*/ifd-ccid.bundle/Contents/Info.plist'; fi
done
```

Ожидается пустой вывод. Если видите записи, ошибки доступа или следы прежней установки у других пользователей, **остановитесь**. Не удаляйте найденное для прохождения проверки. Если клиент уже установлен, начните с [проверки](verification.md).

### Сохранение исходного состояния

До установки зависимостей создайте отдельную папку для загрузки и сохраните в ней исходный список пакетов и текущее значение `core_pattern`. Они пригодятся при [восстановлении](uninstall.md). При повторной загрузке используйте уже созданную папку, не перезаписывая исходные данные.

```bash
(
    set -euo pipefail
    umask 077
    mkdir "$HOME/continent-ap-kit"
    cd "$HOME/continent-ap-kit"
    dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\n' |
        awk '$1 == "ii" {print $2}' | LC_ALL=C sort > packages-before.txt
    cat /proc/sys/kernel/core_pattern > core-before.txt
)
```

## Зависимости из Ubuntu

Обновите списки пакетов. При ошибке загрузки или проверки подписей сначала исправьте её.

```bash
sudo apt-get update
```

Следующий блок отбирает только отсутствующие пакеты. Сначала APT показывает пробный план. Продолжайте, только если он не затрагивает уже установленные пакеты. При запросе введите `да`.

```bash
(
    set -e
    needed=()
    for p in ca-certificates curl libarchive-tools python3 less xsltproc \
        pkexec psmisc procps sysvinit-utils kmod file debianutils \
        libc6 libegl1 libfontconfig1 libfreetype6 libgcc-s1 libgl1 libice6 \
        libsm6 libx11-6 libstdc++6 libglib2.0-0t64 xwayland x11-xserver-utils libegl-mesa0; do
        if [[ $(dpkg-query -W -f='${db:Status-Status}' "$p" 2>/dev/null) != installed ]]; then
            needed+=("$p")
        fi
    done
    if (( ${#needed[@]} )); then
        opts=(--no-remove --no-upgrade --no-install-recommends)
        apt-get -s "${opts[@]}" install "${needed[@]}"
        read -r -p 'Установить указанные зависимости? Введите да для продолжения. ' answer
        [[ $answer == да ]] || exit 1
        sudo apt-get "${opts[@]}" install "${needed[@]}"
    else
        echo 'Все зависимости уже установлены.'
    fi
)
```

`curl` скачивает образ, `bsdtar` из `libarchive-tools` извлекает отдельные файлы без монтирования. `xsltproc` нужен клиенту. Остальные пакеты обеспечивают работу установщика, службы, проверки целостности и графики. При проверке использовались `xsltproc 1.1.45-0.1` и `libegl1 1.7.0-3`. Устанавливайте доступные обновления этих пакетов из Ubuntu 26.04, фиксировать старые версии не требуется.

### Зачем нужен переходный пакет

Старый DEB клиента требует `libegl1-mesa (>= 7.8.1) | libegl1-x11`. Наличие современной `libegl1` само по себе эту зависимость не удовлетворяет. Решение для данного образа — взять с него **один переходный пакет** `libegl1-mesa 18.0.5-0ubuntu0~18.04.1`. В нём только документация и служебные файлы, он зависит от системной `libegl1`. Графические библиотеки остаются из Ubuntu 26.04.

Альтернативу `libgl1-mesa-glx | libgl1` закрывает `libgl1`, а имя `libgcc1` предоставляет `libgcc-s1`. Не подключайте репозитории старой Ubuntu, не заменяйте системную Mesa и не игнорируйте зависимости dpkg.

## Официальный образ

В [центре загрузки производителя](https://www.securitycode.ru/download_center/) выберите «Континент АП/ZTN» → «Континент-АП 4.1 для Linux» → демонстрационную версию 4.1.0.478. Для некоторых загрузок может потребоваться авторизация. Ниже используется [диск 1 для Linux с сайта производителя](https://products.securitycode.ru/Demo/Network/Continent_AP/AP_4_Linux/AP_4_1_Linux/ts_4.1.0.478_linux_fsb_disk1_Distrib.iso). Демоверсия предназначена для ознакомления. Условия и срок использования определяет правообладатель.

```bash
cd "$HOME/continent-ap-kit" &&
curl --fail --location --proto '=https' --retry 3 --continue-at - \
    --output client.iso \
    'https://products.securitycode.ru/Demo/Network/Continent_AP/AP_4_Linux/AP_4_1_Linux/ts_4.1.0.478_linux_fsb_disk1_Distrib.iso'
```

При обрыве повторите тот же блок для докачки. При загрузке через браузер сохраните файл как `client.iso` в папке `continent-ap-kit` домашнего каталога. Проверенный образ содержит **1 192 628 224 байта**.

### Извлечение пакетов и проверка SHA-256

Проверьте образ, извлеките только два пакета и проверьте их. Значения SHA-256 вычислены для проверенного экземпляра. Они позволяют заметить подмену относительно этого экземпляра или ошибку загрузки, но не заменяют подпись производителя. При любом несовпадении остановитесь.

```bash
(
    set -e
    cd "$HOME/continent-ap-kit"
    sha256sum -c - <<'SUM'
290d05aa85000e7c4c01959cb4da9127bc5c398ea83733f494d6749d251ae111  client.iso
SUM
    bsdtar -xOf client.iso 'TS/deb/x86_64/cts-4.1.0-478.ks1_amd64.deb' > cts.deb
    bsdtar -xOf client.iso 'third_party/Ubuntu/Ubuntu-18.04_Server-amd64/libegl1-mesa_18.0.5-0ubuntu0~18.04.1_amd64.deb' > libegl1-mesa.deb
    sha256sum -c - <<'SUM'
7be88cc80ed39eba36d3b3a7a6f6833898fef59bc531863d0990096ee837ebe3  cts.deb
1b70c74a18f8a80a98a8abcdace734a47ca2aa582e4a5aeb41c6876462b0fe4a  libegl1-mesa.deb
SUM
)
```

### Лицензия и состав пакетов

Должны пройти все три проверки. Просмотрите зависимости и содержимое переходного пакета. Прочитайте лицензию до установки, выход из просмотра — клавиша **Q**.

```bash
cd "$HOME/continent-ap-kit" &&
dpkg-deb -f cts.deb Package Version Architecture Depends &&
dpkg-deb -f libegl1-mesa.deb Package Version Architecture Depends &&
dpkg-deb -c libegl1-mesa.deb &&
dpkg-deb --fsys-tarfile cts.deb | tar -xOf - ./usr/share/doc/cts/LICENSE | less
```

## Выбор способа установки

Продолжайте только при согласии с лицензией и совпадении трёх контрольных сумм. Для установки нужны `cts.deb` и `libegl1-mesa.deb` в `$HOME/continent-ap-kit`. Выберите **один** способ.

- [Автоматическая установка](automation.md) — скрипт проверит план и запустит службу.
- [Ручная установка](installation.md) — выполните команды в терминале без скачивания репозитория.

---

[↑ К разделам](../README.md#документация) · [Решение проблем](troubleshooting.md) · [Удаление и восстановление](uninstall.md)
