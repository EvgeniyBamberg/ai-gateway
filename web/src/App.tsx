import {
  Anchor,
  Badge,
  Container,
  Grid,
  Group,
  Paper,
  SimpleGrid,
  Stack,
  Text,
  ThemeIcon,
  Title,
  Tooltip,
} from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "./api";
import { OrderForm } from "./OrderForm";
import { OrderPanel } from "./OrderPanel";
import { RecentOrders } from "./RecentOrders";

const REPO = "https://github.com/EvgeniyBamberg/ai-gateway";

const STEPS = [
  ["1", "Заказ", "Вы описываете сцену и выбираете качество. Цена фиксируется сразу."],
  ["2", "Выбор модели", "Из моделей OpenRouter сервис берёт ту, у которой дешевле всего годный ролик: цена попытки ÷ доля годных."],
  ["3", "Генерация и проверка", "Каждый ролик проверяется на брак. Брак — новая попытка, упавший провайдер — переключение на запасного."],
  ["4", "Оплата за результат", "Платите только за принятый ролик. Не вышло в пределах лимита — 0."],
];

export function App() {
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const [orderId, setOrderId] = useState<string | null>(null);
  const demo = config.data?.mode !== "live";

  return (
    <Container size="xl" py="lg">
      <Stack gap="lg">
        <Group justify="space-between" align="flex-start">
          <div>
            <Group gap="sm">
              <Title order={1}>AI Gateway</Title>
              {config.data && (
                <Tooltip
                  multiline
                  w={300}
                  label={
                    demo
                      ? "Весь путь заказа настоящий: очередь, выбор модели, учёт денег. Подменены только платные вызовы: ролик — заглушка, проверка брака — случайный вердикт."
                      : "Настоящая генерация через OpenRouter и проверка брака vision-моделью."
                  }
                >
                  <Badge color={demo ? "orange" : "teal"} variant="light" size="lg">
                    {demo ? "Демо-режим" : "Боевой режим"}
                  </Badge>
                </Tooltip>
              )}
            </Group>
            <Text c="dimmed" size="lg">
              Короткие AI-ролики. Платите только за годный результат.
            </Text>
          </div>
          <Group gap="md">
            <Anchor href={REPO} target="_blank">
              Код на GitHub
            </Anchor>
            <Anchor href="/api/docs" target="_blank">
              API
            </Anchor>
          </Group>
        </Group>

        <SimpleGrid cols={{ base: 1, sm: 2, md: 4 }} spacing="sm">
          {STEPS.map(([n, title, text]) => (
            <Paper key={n} withBorder p="sm" radius="md">
              <Group gap="xs" mb={4} wrap="nowrap">
                <ThemeIcon size="sm" radius="xl" variant="light">
                  {n}
                </ThemeIcon>
                <Text fw={600}>{title}</Text>
              </Group>
              <Text size="sm" c="dimmed">
                {text}
              </Text>
            </Paper>
          ))}
        </SimpleGrid>

        <Grid gutter="lg">
          <Grid.Col span={{ base: 12, md: 5 }}>
            <OrderForm onCreated={(o) => setOrderId(o.id)} />
          </Grid.Col>
          <Grid.Col span={{ base: 12, md: 7 }}>
            <OrderPanel orderId={orderId} />
          </Grid.Col>
        </Grid>

        <RecentOrders onSelect={setOrderId} />
      </Stack>
    </Container>
  );
}
