# Континент-АП на Ubuntu 26.04 LTS · amd64

Пошаговая установка **«Континент-АП» 4.1.0-478 для Linux, исполнение КС1** на Ubuntu Desktop. В конце можно открыть окно клиента и проверить службу и целостность файлов локально. Образы и пакеты нужно получить у производителя.

> [!IMPORTANT]
> Это неофициальная инструкция. В [описании продукта](https://www.securitycode.ru/products/skzi-kontinent-ap/) и [примечаниях к выпуску Linux, стр. 3](https://www.securitycode.ru/upload/iblock/278/736vgyblu992fanrjtgbifzv9q3wp0ey/Continent-AP%20-%20Release%20Notes%20Linux.pdf) указаны Ubuntu 14.04 и 18.04. Ubuntu 26.04 в перечень не входит. Успешный локальный тест не подтверждает официальную поддержку или соответствие требованиям сертифицированной эксплуатации.

**Порядок работы** — выполните шаги 1–3, выберите [автоматическую](#автоматическая-установка) или [ручную](#ручная-установка) установку, затем перейдите к [проверке](#проверка-и-первый-запуск). При ошибке остановитесь и откройте [диагностику](docs/diagnostics.md). [Удаление и восстановление](docs/removal.md) стоит прочитать до начала работы.

## Что проверено

| Среда | Результат |
| --- | --- |
| Ubuntu Desktop 26.04.1 LTS, amd64, ядро `7.0.0-56-generic`, GNOME, Wayland и XWayland | Установка КС1, запуск `cts.service`, процесс `ctsd`, контроль целостности и открытие обычного окна клиента. Перезагрузку на этом компьютере не проверяли. |
| Ubuntu 26.04.1 LTS Minimal Cloud, amd64, ядро `7.0.0-48-generic` | В двух отдельных снимках проверены ручная и автоматическая установка, запуск службы, целостность, повторная загрузка ОС и удаление. Повторный запуск установщика прошёл без изменений. Проверена очистка шести оставшихся ссылок и ярлыков. |

Виртуальная машина работала без сети и рабочего стола. Пакеты Ubuntu для неё подготовлены по подписанным индексам, два DEB переданы с локального диска. Вместо сетевого обновления индексов использован проверенный кэш. Загрузка и извлечение из ISO проверены отдельно. Ввод пароля `sudo` и восстановление всей системы из снимка в этот тест не входили. Полный проход на чистой Ubuntu Desktop не проверялся.

Проверенная сборка на сайте обозначена как **4.1.0.478**, в пакете Debian — **4.1.0-478**. Другие сборки, исполнения, архитектуры и обновление уже установленного клиента не проверялись.

## 1. Подготовка системы

Нужна чистая Ubuntu 26.04 с рабочим столом, обычной учётной записью с правом `sudo`, systemd, поддержкой PPP и TUN в ядре и доступом к репозиториям Ubuntu и сайту производителя. Для процессора и памяти ориентируйтесь на требования рабочего стола. Производитель указывает 300 МБ для программы. Для образа, временных копий и пакетов оставьте **не менее 3 ГБ** свободного места. Если разделы раздельные, проверьте место в домашнем каталоге, `/var/tmp` и `/usr`.

Сначала прочитайте [руководство производителя для Linux, стр. 7–8 и 12–14](https://www.securitycode.ru/upload/iblock/2dc/6lwpcrxiv2okgmm0l38nrzfu5td1fwgn/Continent-AP%20-%20Operation%20Guide%20Linux.pdf), включая ограничения по службам удалённого управления. Убедитесь, что условия использования вам подходят. Создайте снимок системы или резервную копию, из которой умеете восстанавливать данные.

> [!WARNING]
> Пакет добавляет системную службу и автозапуск графического клиента. При настройке он записывает параметр аварийных дампов, временно расширяет доступ к PC/SC через polkit и может править настройки драйвера CCID. Оба способа ниже восстанавливают исходное отсутствие первых двух настроек. Если даже временное изменение недопустимо, используйте отдельную тестовую машину.

Откройте терминал сочетанием **Ctrl+Alt+T**. Блоки команд рассчитаны на Bash. Копируйте каждый блок целиком. Только команды с `sudo` требуют прав администратора. При вводе пароля терминал не показывает символов.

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

Ожидается пустой вывод. Если видите записи, ошибки доступа или следы прежней установки у других пользователей, **остановитесь**. Не удаляйте найденное для прохождения проверки. Если клиент уже установлен, начните с [проверки](#проверка-и-первый-запуск).

Создайте отдельную папку для загрузки и сохраните в ней исходный список пакетов и текущее значение `core_pattern`. Они пригодятся при [восстановлении](docs/removal.md). При повторной загрузке используйте уже созданную папку, не перезаписывая исходные данные.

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

## 2. Зависимости из Ubuntu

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

### Зачем нужен ещё один пакет

Старый DEB клиента требует `libegl1-mesa (>= 7.8.1) | libegl1-x11`. Наличие современной `libegl1` само по себе эту зависимость не удовлетворяет. Решение для данного образа — взять с него **один переходный пакет** `libegl1-mesa 18.0.5-0ubuntu0~18.04.1`. В нём только документация и служебные файлы, он зависит от системной `libegl1`. Графические библиотеки остаются из Ubuntu 26.04.

Альтернативу `libgl1-mesa-glx | libgl1` закрывает `libgl1`, а имя `libgcc1` предоставляет `libgcc-s1`. Не подключайте репозитории старой Ubuntu, не заменяйте системную Mesa и не игнорируйте зависимости dpkg.

## 3. Официальный образ и проверка файлов

В [центре загрузки производителя](https://www.securitycode.ru/download_center/) выберите «Континент АП/ZTN» → «Континент-АП 4.1 для Linux» → демонстрационную версию 4.1.0.478. Для некоторых загрузок может потребоваться авторизация. Ниже используется [диск 1 для Linux с сайта производителя](https://products.securitycode.ru/Demo/Network/Continent_AP/AP_4_Linux/AP_4_1_Linux/ts_4.1.0.478_linux_fsb_disk1_Distrib.iso). Демоверсия предназначена для ознакомления. Условия и срок использования определяет правообладатель.

```bash
cd "$HOME/continent-ap-kit" &&
curl --fail --location --proto '=https' --retry 3 --continue-at - \
    --output client.iso \
    'https://products.securitycode.ru/Demo/Network/Continent_AP/AP_4_Linux/AP_4_1_Linux/ts_4.1.0.478_linux_fsb_disk1_Distrib.iso'
```

При обрыве повторите тот же блок для докачки. При загрузке через браузер сохраните файл как `client.iso` в папке `continent-ap-kit` домашнего каталога. Проверенный образ содержит **1 192 628 224 байта**.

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

Должны пройти все три проверки. Просмотрите зависимости и содержимое переходного пакета. Прочитайте лицензию до установки, выход из просмотра — клавиша **Q**.

```bash
cd "$HOME/continent-ap-kit" &&
dpkg-deb -f cts.deb Package Version Architecture Depends &&
dpkg-deb -f libegl1-mesa.deb Package Version Architecture Depends &&
dpkg-deb -c libegl1-mesa.deb &&
dpkg-deb --fsys-tarfile cts.deb | tar -xOf - ./usr/share/doc/cts/LICENSE | less
```

Продолжайте только при согласии с условиями. Теперь выберите **один** из следующих способов.

## Автоматическая установка

На странице репозитория выберите **Code → Download ZIP**, распакуйте архив. В файловом менеджере откройте каталог, где лежат `README.md` и папка `scripts`, затем из контекстного меню выберите «Открыть в терминале». Просмотрите скрипты перед запуском. Выполняйте их без `sudo`.

Сначала запустите проверку без изменения системы.

```bash
python3 -I scripts/install.py --packages "$HOME/continent-ap-kit"
```

Скрипт проверяет систему, контрольные суммы, поля DEB, конфликты файлов и план APT. Должны появиться ровно два новых пакета — `libegl1-mesa` и `cts`. После сообщения «Проверка пройдена» запустите установку.

```bash
python3 -I scripts/install.py --packages "$HOME/continent-ap-kit" --install
```

Права администратора нужны для установки пакетов, восстановления настроек и управления службой. Скрипт проверит результат и не будет перезагружать компьютер. При повторном запуске он распознает установленную сборку и не станет её переустанавливать. При ошибке после запуска dpkg автоматического удаления нет. Следуйте [порядку восстановления](docs/removal.md).

Дополнительные режимы `install.py` можно посмотреть через `python3 -I scripts/install.py --help`. Вместо `--packages` можно указать `--iso`, чтобы извлечь файлы во временную папку. По умолчанию используется `$HOME/continent-ap-kit/client.iso`. Для одной только сверки файлов, в том числе на уже установленной системе, выполните следующую команду.

```bash
python3 -I scripts/install.py --iso "$HOME/continent-ap-kit/client.iso" --verify-only
```

Переходите к [проверке и первому запуску](#проверка-и-первый-запуск).

## Ручная установка

Для этого способа скачивать репозиторий не нужно. После шагов 1–3 проверьте план APT без изменения системы.

```bash
cd "$HOME/continent-ap-kit" &&
LC_ALL=C apt-get -s --no-remove --no-upgrade --no-install-recommends \
    install ./libegl1-mesa.deb ./cts.deb
```

Ожидаются строки `Inst libegl1-mesa` и `Inst cts` и итог `0 upgraded, 2 newly installed, 0 to remove`. При другом плане остановитесь и проверьте [зависимости](docs/diagnostics.md).

Следующий блок устанавливает пакеты в указанном порядке. Он проверяет отсутствие настроек до установки и убирает только появившуюся ссылку с ожидаемой целью и файл с единственной известной строкой. Символ `&` в строке взят из пакета. Блок выполняет проверку настроек и при ненулевом коде dpkg. Не прерывайте его.

```bash
(
    set -eu
    cd "$HOME/continent-ap-kit"
    rules=/usr/share/polkit-1/rules.d
    rule="$rules/cts.rules"
    conf=/etc/sysctl.conf
    test -d "$rules" && test -x "$rules" || { echo 'Проверьте доступ к polkit'; exit 1; }
    for f in "$rule" "$conf" /etc/cts /usr/share/cts "$HOME/.cts"; do
        if [[ -e $f || -L $f ]]; then echo "Путь уже занят — $f"; exit 1; fi
    done
    cmp core-before.txt /proc/sys/kernel/core_pattern
    sha256sum -c - <<'SUM'
7be88cc80ed39eba36d3b3a7a6f6833898fef59bc531863d0990096ee837ebe3  cts.deb
1b70c74a18f8a80a98a8abcdace734a47ca2aa582e4a5aeb41c6876462b0fe4a  libegl1-mesa.deb
SUM
    status=0
    sudo dpkg -i ./libegl1-mesa.deb ./cts.deb || status=$?
    if [[ -L $rule && $(readlink "$rule") == /etc/cts/cts.polkit.rules ]]; then
        sudo unlink "$rule" || status=1
    fi
    if [[ -f $conf && ! -L $conf ]] &&
        printf '%s\n' 'kernel.core_pattern = /var/crash/core-%e-%s-%u-%g-&p-%t' | cmp -s - "$conf"; then
        sudo unlink "$conf" || status=1
    fi
    for f in "$rule" "$conf"; do
        if [[ -e $f || -L $f ]]; then echo "Остановлено. Проверьте $f"; exit 1; fi
    done
    cmp core-before.txt /proc/sys/kernel/core_pattern
    if (( status != 0 )); then echo 'Установка не завершена'; exit "$status"; fi
    echo 'Пакеты установлены, настройки проверены.'
)
```

Проверьте итог. Должны быть две строки со статусом `ii` и ожидаемыми версиями. `dpkg --audit` должен завершиться без вывода.

```bash
dpkg-query -W -f='${db:Status-Abbrev} ${Package} ${Version}\n' libegl1-mesa cts
dpkg --audit
```

Попросите systemd перечитать описание службы. Пакет должен включить её автозапуск (`enabled`). Запустите службу для первичной проверки.

```bash
sudo systemctl daemon-reload &&
systemctl is-enabled cts.service &&
sudo systemctl start cts.service
```

## Проверка и первый запуск

Выполните проверку после установки. Производитель требует перезагрузку для завершения установки. Если проверки успешны, сохраните работу, перезагрузитесь обычным способом через меню Ubuntu и **повторите проверку**.

```bash
systemctl is-enabled cts.service
systemctl is-active cts.service
systemctl show cts.service -p SubState -p Result
pgrep -x ctsd
/usr/share/cts/bin/cts version
/usr/share/cts/bin/ctsic check
```

Ожидаются `enabled`, `active`, `SubState=running`, `Result=success`, номер процесса, версия `4.1.0-478 (KC1)` и строка `Integrity check successful`. При другой версии, сбое службы или контроля целостности остановитесь и откройте [диагностику](docs/diagnostics.md).

В каталоге репозитория можно вместо этих команд запустить `check.sh`. Он также проверяет устройства PPP и TUN, модуль `ppp_synctty` и отсутствие двух системных записей, оговорённое в этой инструкции. Скрипт не меняет настройки и не перезапускает службу.

```bash
bash scripts/check.sh
```

### Графический интерфейс

В меню приложений найдите **Континент-АП** или **Continent-RA**. Выбирайте обычный режим. Если клиент уже запущен автоматически, откройте его окно. Для запуска из терминала рабочего стола используйте команду без `sudo`.

```bash
/usr/share/cts/bin/ctsg
```

Признак успеха — открылось окно управления клиентом. Терминал может оставаться занят до закрытия приложения. Административные ярлыки этой сборки на Ubuntu 26.04 могут не работать.

## Диагностика и удаление

- [Ошибки зависимостей, предупреждения установщика, служба и графика](docs/diagnostics.md)
- [Удаление, проверка оставшихся файлов и восстановление исходного состояния](docs/removal.md)

## Проверка кода

Набор тестов проверяет защитные условия установщика на искусственных данных. Для него не нужны права администратора, образ или установленный клиент. Запускайте из корня репозитория.

```bash
python3 -I -B -m unittest discover -s tests -v
bash -n scripts/check.sh
```
