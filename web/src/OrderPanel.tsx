import {
  Alert,
  Anchor,
  AspectRatio,
  Badge,
  Blockquote,
  Group,
  Loader,
  Paper,
  Progress,
  SimpleGrid,
  Skeleton,
  Stack,
  Text,
  Timeline,
  Title,
} from "@mantine/core";
import { useQuery } from "@tanstack/react-query";

import { api, usd, type Attempt, type Order } from "./api";
import { attemptStatus, orderStatus, shortModel } from "./labels";

export function OrderPanel({ orderId }: { orderId: string | null }) {
  const order = useQuery({
    queryKey: ["order", orderId],
    queryFn: () => api.order(orderId!),
    enabled: orderId !== null,
    // Live view: poll while the worker is still producing the clip.
    refetchInterval: (q) => (q.state.data?.status === "in_progress" ? 1500 : false),
  });

  if (orderId === null) {
    return (
      <Paper withBorder p="xl" radius="lg" h="100%">
        <Stack align="center" justify="center" h="100%" gap="xs" py="xl">
          <Text size="xl">🎬</Text>
          <Text fw={600}>Здесь появится ход работы</Text>
          <Text size="sm" c="dimmed" ta="center" maw={380}>
            Оформите заказ: в реальном времени будет видно, какую модель выбрал сервис, сколько
            попыток ушло в брак, сколько это стоило и итоговый ролик.
          </Text>
        </Stack>
      </Paper>
    );
  }
  if (!order.data) {
    return <Skeleton h={480} radius="lg" />;
  }
  return <OrderView order={order.data} />;
}

function OrderView({ order }: { order: Order }) {
  const status = orderStatus[order.status];
  const spentShare = (Number(order.spent_usd) / Number(order.spending_cap_usd)) * 100;
  return (
    <Paper withBorder p="lg" radius="lg">
      <Stack gap="md">
        <Group justify="space-between">
          <Title order={3}>Заказ · {order.tariff_code}</Title>
          <Badge size="lg" color={status.color} leftSection={order.status === "in_progress" ? <Loader size={12} color="white" /> : null}>
            {status.label}
          </Badge>
        </Group>
        <Blockquote p="sm" color="violet">
          {order.prompt}
        </Blockquote>

        {order.video_url && (
          <AspectRatio ratio={16 / 9}>
            <video src={order.video_url} controls autoPlay muted loop style={{ borderRadius: 8, background: "#000" }} />
          </AspectRatio>
        )}
        {order.status === "failed" && (
          <Alert color="red" title="Годный ролик не получился">
            Сервис исчерпал лимит трат или все подходящие модели недоступны. Клиент ничего не
            платит, потери сервиса ограничены лимитом.
          </Alert>
        )}

        <SimpleGrid cols={{ base: 2, sm: 4 }} spacing="xs">
          <Stat label="Клиент платит" value={usd(order.amount_due_usd)} hint={`цена ${usd(order.price_usd)}`} />
          <Stat label="Потрачено на генерации" value={usd(order.spent_usd)} />
          <Stat label="Маржа" value={usd(order.margin_usd)} color={Number(order.margin_usd) >= 0 ? "teal" : "red"} />
          <Stat label="Лимит трат" value={usd(order.spending_cap_usd)} hint="худший случай" />
        </SimpleGrid>
        <Progress value={Math.min(spentShare, 100)} color={spentShare > 80 ? "red" : "violet"} size="sm" />

        <Title order={5}>Попытки</Title>
        {order.attempts.length === 0 && <Text c="dimmed">Заказ в очереди…</Text>}
        <Timeline bulletSize={22} lineWidth={2} active={order.attempts.length}>
          {order.attempts.map((a) => (
            <Timeline.Item key={a.no} color={attemptStatus[a.status].color} title={<AttemptTitle attempt={a} />}>
              <AttemptBody attempt={a} />
            </Timeline.Item>
          ))}
        </Timeline>
      </Stack>
    </Paper>
  );
}

function AttemptTitle({ attempt }: { attempt: Attempt }) {
  return (
    <Group gap="xs">
      <Text fw={600}>Попытка {attempt.no}</Text>
      <Text c="dimmed" size="sm">
        {shortModel(attempt.model)} · {attempt.variant_id.split("@")[1]}
      </Text>
    </Group>
  );
}

function AttemptBody({ attempt }: { attempt: Attempt }) {
  const s = attemptStatus[attempt.status];
  return (
    <Stack gap={2}>
      <Group gap="xs">
        {attempt.status === "running" && <Loader size="xs" />}
        <Text size="sm" c={s.color} fw={500}>
          {s.label}
        </Text>
        <Text size="sm" c="dimmed" td={attempt.status === "errored" ? "line-through" : undefined}>
          {usd(attempt.cost_usd)}
        </Text>
      </Group>
      {attempt.note && (
        <Text size="sm" c="dimmed">
          {attempt.note}
        </Text>
      )}
      {attempt.status === "rejected" && attempt.video_url && (
        <Anchor href={attempt.video_url} target="_blank" size="xs">
          посмотреть забракованный ролик
        </Anchor>
      )}
    </Stack>
  );
}

function Stat({ label, value, hint, color }: { label: string; value: string; hint?: string; color?: string }) {
  return (
    <Paper withBorder p="xs" radius="md">
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text fw={700} size="lg" c={color}>
        {value}
      </Text>
      {hint && (
        <Text size="xs" c="dimmed">
          {hint}
        </Text>
      )}
    </Paper>
  );
}
