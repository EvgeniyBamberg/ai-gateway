import type { AttemptStatus, OrderStatus, Tariff } from "./api";

export const qualityLabel: Record<Tariff["quality"], string> = {
  economy: "Эконом",
  premium: "Премиум",
};

export const orderStatus: Record<OrderStatus, { label: string; color: string }> = {
  in_progress: { label: "В работе", color: "blue" },
  accepted: { label: "Готово", color: "teal" },
  failed: { label: "Не удалось", color: "red" },
};

export const attemptStatus: Record<AttemptStatus, { label: string; color: string }> = {
  running: { label: "Генерация и проверка…", color: "blue" },
  accepted: { label: "Годно", color: "teal" },
  rejected: { label: "Брак", color: "orange" },
  errored: { label: "Ошибка провайдера, не оплачивается", color: "gray" },
};

export const shortModel = (model: string) => model.split("/").pop() ?? model;

export const tariffTitle = (t: Tariff) =>
  `${t.resolution.toUpperCase()} · ${qualityLabel[t.quality]}`;
