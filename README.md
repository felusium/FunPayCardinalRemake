## Установка на Ubuntu/Debian

Автоматический установщик подходит для Ubuntu/Debian-серверов с `systemd`.

```bash
wget https://raw.githubusercontent.com/felusium/FunPayCardinalRemake/main/install-fpc.sh -O install-fpc.sh && bash install-fpc.sh
```

Установщик:

- загружает файлы только из этого репозитория;
- устанавливает системные зависимости;
- создает отдельного Linux-пользователя для запуска;
- создает виртуальное окружение Python;
- устанавливает Python-зависимости из `requirements.txt`;
- создает systemd-сервис `FunPayCardinalRemake`;
- предлагает добавить сервис в автозапуск;
- запускает первичную настройку.

- `configs/`;
- `storage/`;
- `plugins/`;
- `logs/`.

Полезные команды после установки:

```bash
sudo systemctl status FunPayCardinalRemake@fpc.service -n 100
sudo systemctl stop FunPayCardinalRemake@fpc.service
sudo systemctl start FunPayCardinalRemake@fpc.service
sudo systemctl restart FunPayCardinalRemake@fpc.service
sudo systemctl enable FunPayCardinalRemake@fpc.service
sudo journalctl -u FunPayCardinalRemake@fpc.service -n 100 --no-pager
```

Если при установке вы указали другого Linux-пользователя вместо `fpc`, замените `fpc` в командах на свое имя пользователя.

## Ручная установка на Linux

Этот вариант подходит для Linux без автоматического установщика или если нужно запускать бота вручную без `systemd`.

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
git clone https://github.com/felusium/FunPayCardinalRemake.git
cd FunPayCardinalRemake
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
pip install -r requirements.txt
python main.py
```

Для повторного запуска:

```bash
cd FunPayCardinalRemake
source .venv/bin/activate
python main.py
```

## Установка на Android через Termux

Termux не использует `systemd`, поэтому Ubuntu-установщик для него не подходит. Запускайте бота вручную или через `tmux`.

```bash
pkg update && pkg upgrade
pkg install python git clang rust make pkg-config libjpeg-turbo zlib libxml2 libxslt openssl libffi
git clone https://github.com/felusium/FunPayCardinalRemake.git
cd FunPayCardinalRemake
python -m venv .venv
source .venv/bin/activate
python -m pip install -U pip setuptools wheel
pip install --no-cache-dir -r requirements.txt
python main.py
```

Чтобы бот продолжал работать после закрытия сессии, используйте `tmux`:

```bash
pkg install tmux
termux-wake-lock
cd FunPayCardinalRemake
tmux new -s fpc
source .venv/bin/activate
python main.py
```

Выйти из `tmux`, не останавливая бота: нажмите `Ctrl+B`, затем `D`.

Вернуться к боту:

```bash
tmux attach -t fpc
```
