# FunPayCardinalRemake 1.0.18.5

Ядро: официальный FunPayCardinal v0.1.18.2 (`a0bbcc150188f6ea1d84df723ab631f459cedd84`) поверх Remake 1.0.18.4. Установщик, настройки доступа в Telegram, RU/UK и зафиксированные зависимости ядра сохранены. Старые настройки и хранилища этот архив не содержит.

В полном архиве: AutoStars 1.16.39, AutoGift 1.3.12, BalanceSend 2.3 и OldOrders 2.1.0. Дробное количество лотов Stars/Gifts не округляется: автовыдача не запускается, запись с ID заказа появляется в логе. Запасной приём из системного чата остаётся.

## Обновление действующего VPS

Загрузи полный ZIP в домашнюю папку администратора. Не используй `/update` для установки локальной сборки. Перед обновлением дождись завершения активного пакета. Не удаляй журналы оплат даже при наличии неподтверждённых транзакций.

Команды выполняй по одной. При ошибке остановись. Пути рассчитаны на описанную установку `fpcr`:

```bash
stage=$(mktemp -d)
unzip "$HOME/FunPayCardinalRemake-1.0.18.5-with-plugins.zip" -d "$stage"
src="$stage/FunPayCardinalRemake-1.0.18.5"
app=/home/fpcr/FunPayCardinalRemake
backup="/root/cardinal-code-$(date +%Y%m%d-%H%M%S)"
sudo -u fpcr /home/fpcr/pyvenv/bin/python -m pip check
sudo -u fpcr /home/fpcr/pyvenv/bin/python -B -c 'import telethon, socks, tonutils, ton_core, pyfragment'
sudo rsync -rni --exclude=storage --exclude=configs --exclude=logs --exclude=__pycache__ "$src/" "$app/"
sudo systemctl stop FunPayCardinalRemake@fpcr.service
sudo install -d -m 0700 "$backup"
sudo rsync -rpt --chown=fpcr:fpcr --backup --backup-dir="$backup" --exclude=storage --exclude=configs --exclude=logs --exclude=__pycache__ "$src/" "$app/"
sudo systemctl start FunPayCardinalRemake@fpcr.service
systemctl is-active FunPayCardinalRemake@fpcr.service
```

Проверь, что админка и панели плагинов открываются. Лента может создать штатные файлы `storage/cache/events_cursors.json` и `storage/cache/processed_orders.json`. Не удаляй их, SQLite, конфиги, Telegram-сессии и credentials.

Настроенное окружение не переустанавливается: на этом обновлении версии библиотек не менялись. Если проверка импорта не проходит, не продолжай установку в рабочий процесс. Для AutoStars предусмотрена отдельная установка закреплённых SDK через `AutoStars.py --install-deps` в остановленном или новом Python 3.12 venv. Полноценный запуск на реальном аккаунте в офлайн-тесты не входит.
