# Навигация для преподавателя

| Что проверить | Где открыть |
| --- | --- |
| Код, входные данные и команды запуска | [README.md](README.md) |
| Quality CI | [Список запусков](https://github.com/zaydu7in/budget-pulse/actions/workflows/quality.yml) · [Конфигурация](.github/workflows/quality.yml) |
| Project CI | [Список запусков](https://github.com/zaydu7in/budget-pulse/actions/workflows/project.yml) · [Конфигурация](.github/workflows/project.yml) |
| Успешный запуск Quality CI | [Журналы Ruff и unittest](https://github.com/zaydu7in/budget-pulse/actions/runs/47112476063) |
| Успешный запуск Project CI | [Отчёт во вкладке Summary](https://github.com/zaydu7in/budget-pulse/actions/runs/47112476303) |
| Результат Project CI | [Скачать архив budget-report-2026-11](https://github.com/zaydu7in/budget-pulse/actions/runs/47112476303/artifacts/15723341425) |
| Использование ИИ | [AI_MODELS.md](AI_MODELS.md) |

Запуски в таблице относятся к [коммиту с исходным кодом и обоими workflow](https://github.com/zaydu7in/budget-pulse/commit/5af638d281b3d0260067d0d122afb9ef80d2a04e). После него в этот файл добавлены ссылки. Повторные проверки `main` доступны в списках запусков.

На странице запуска Quality CI откройте задания **Статический анализ (Ruff)** и **Расчёты и запуск CLI (unittest)**, чтобы посмотреть команды и журналы. Успешный запуск отмечен зелёной галочкой.

На странице запуска Project CI вкладка **Summary** показывает отчёт. В разделе **Artifacts** можно скачать `budget-report-2026-11`. В архив входят `report.md`, `categories.csv` и `SHA256SUMS.txt`. Для скачивания войдите в GitHub. Раздельные столбцы CSV позволяют сверить расходы и лимиты, а контрольные суммы — проверить целостность файлов командой `sha256sum -c SHA256SUMS.txt` после распаковки архива.

Ожидаемый результат на примере за ноябрь 2026 года — 11 операций на 12 749,70 ₽. Перерасход по категории «Кафе» — 235,60 ₽. Расходы без лимита по категории «Подарки» — 849,90 ₽.
