import logging
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.db import SessionLocal
from app.models import DiseaseClass, Indicator

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# Справочник показателей (income + poverty)
# (code, name, unit, category, frequency)
INDICATORS = [
    ("income_total", "Денежные доходы всего", "млрд руб/год", "income", "yearly"),
    (
        "expenses_total",
        "Потребительские расходы всего",
        "млрд руб/год",
        "income",
        "yearly",
    ),
    (
        "income_per_capita",
        "Денежные доходы на душу населения",
        "руб/мес",
        "income",
        "yearly",
    ),
    (
        "expenses_per_capita",
        "Потребительские расходы на душу населения",
        "руб/мес",
        "income",
        "yearly",
    ),
    (
        "income_per_capita_index",
        "Денежные доходы на душу, % к пред. году",
        "% к пред. году",
        "income",
        "yearly",
    ),
    (
        "expenses_per_capita_index",
        "Потребительские расходы на душу, % к пред. году",
        "% к пред. году",
        "income",
        "yearly",
    ),
    (
        "real_income_index",
        "Реальные денежные доходы, % к пред. году",
        "% к пред. году",
        "income",
        "yearly",
    ),
    (
        "real_disposable_income_index",
        "Реальные располагаемые денежные доходы, % к пред. году",
        "% к пред. году",
        "income",
        "yearly",
    ),
    (
        "poverty_rate",
        "Доля населения с денежными доходами ниже прожиточного минимума и границы бедности",
        "%",
        "poverty",
        "yearly",
    ),
]

# Справочник классов болезней
# (code, name, is_total)
DISEASE_CLASSES = [
    ("all", "Все болезни", True),
    ("infectious", "некоторые инфекционные и паразитарные болезни", False),
    ("neoplasms", "новообразования", False),
    (
        "blood",
        "болезни крови, кроветворных органов и отдельные нарушения, вовлекающие иммунный механизм",
        False,
    ),
    (
        "endocrine",
        "болезни эндокринной системы, расстройства питания и нарушения обмена веществ",
        False,
    ),
    ("nervous", "болезни нервной системы", False),
    ("eye", "болезни глаза и его придаточного аппарата", False),
    ("ear", "болезни уха и сосцевидного отростка", False),
    ("circulatory", "болезни системы кровообращения", False),
    ("respiratory", "болезни органов дыхания", False),
    ("digestive", "болезни органов пищеварения", False),
    ("skin", "болезни кожи и подкожной клетчатки", False),
    (
        "musculoskeletal",
        "болезни костно-мышечной системы и соединительной ткани",
        False,
    ),
    ("genitourinary", "болезни мочеполовой системы", False),
    ("pregnancy", "беременность, роды и послеродовой период", False),
    (
        "congenital",
        "врожденные аномалии (пороки развития), деформации и хромосомные нарушения",
        False,
    ),
    (
        "injuries",
        "травмы, отравления и некоторые другие последствия воздействия внешних причин",
        False,
    ),
]


def seed_indicators(session) -> tuple[int, int]:
    """Добавляет недостающие показатели. Возвращает (added, skipped)."""
    existing = set(session.execute(select(Indicator.code)).scalars().all())
    added = skipped = 0
    for code, name, unit, category, frequency in INDICATORS:
        if code in existing:
            skipped += 1
            continue
        session.add(
            Indicator(
                code=code, name=name, unit=unit, category=category, frequency=frequency
            )
        )
        added += 1
    return added, skipped


def seed_disease_classes(session) -> tuple[int, int]:
    """Добавляет недостающие классы болезней. Возвращает (added, skipped)."""
    existing = set(session.execute(select(DiseaseClass.code)).scalars().all())
    added = skipped = 0
    for code, name, is_total in DISEASE_CLASSES:
        if code in existing:
            skipped += 1
            continue
        session.add(DiseaseClass(code=code, name=name, is_total=is_total))
        added += 1
    return added, skipped


def main():
    with SessionLocal() as session:
        a1, s1 = seed_indicators(session)
        a2, s2 = seed_disease_classes(session)
        session.commit()

    logger.info(f"indicator:     добавлено {a1}, пропущено {s1}")
    logger.info(f"disease_class: добавлено {a2}, пропущено {s2}")

    # Контрольная проверка
    with SessionLocal() as session:
        n_ind = len(session.execute(select(Indicator)).scalars().all())
        n_dis = len(session.execute(select(DiseaseClass)).scalars().all())
    logger.info(f"Итого в БД: indicator={n_ind}, disease_class={n_dis}")


if __name__ == "__main__":
    main()
