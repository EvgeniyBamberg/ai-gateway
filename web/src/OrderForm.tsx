import {
  Alert,
  Button,
  Group,
  Paper,
  Radio,
  SimpleGrid,
  Skeleton,
  Stack,
  Text,
  TextInput,
  Textarea,
  Title,
} from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, usd, type Order } from "./api";
import { shortModel, tariffTitle } from "./labels";

const EXAMPLES = [
  "Кот-бариста рисует латте-арт в уютной кофейне, крупный план, тёплый свет",
  "Дрон пролетает над ночным Минском, огни проспекта, медленный плавный полёт",
  "Флакон духов на мокром камне, капли воды, рекламная съёмка, макро",
];

export function OrderForm({ onCreated }: { onCreated: (order: Order) => void }) {
  const queryClient = useQueryClient();
  const tariffs = useQuery({ queryKey: ["tariffs"], queryFn: api.tariffs });
  const [prompt, setPrompt] = useState("");
  const [customer, setCustomer] = useState("");
  const [code, setCode] = useState<string | null>(null);

  const selected = tariffs.data?.find((t) => t.code === code) ?? tariffs.data?.[0];
  const create = useMutation({
    mutationFn: api.createOrder,
    onSuccess: (order) => {
      onCreated(order);
      queryClient.invalidateQueries({ queryKey: ["orders"] });
    },
  });

  const canSubmit = prompt.trim().length >= 3 && selected && !create.isPending;
  const submit = () =>
    selected &&
    create.mutate({
      customer: customer.trim() || "гость",
      tariff_code: selected.code,
      prompt: prompt.trim(),
    });

  return (
    <Paper withBorder p="lg" radius="lg">
      <Stack gap="md">
        <Title order={3}>Новый заказ</Title>

        <Textarea
          label="Что снять?"
          description="Опишите сцену: кто, что делает, где, какой свет и движение камеры"
          placeholder={EXAMPLES[0]}
          autosize
          minRows={3}
          maxLength={2000}
          value={prompt}
          onChange={(e) => setPrompt(e.currentTarget.value)}
        />
        <Group gap="xs">
          <Text size="xs" c="dimmed">
            Примеры:
          </Text>
          {EXAMPLES.map((example, i) => (
            <Button key={example} size="compact-xs" variant="light" onClick={() => setPrompt(example)}>
              {["Кот-бариста", "Ночной Минск", "Духи, макро"][i]}
            </Button>
          ))}
        </Group>

        <div>
          <Text size="sm" fw={500} mb={6}>
            Качество и длительность
          </Text>
          {tariffs.isLoading && <Skeleton h={180} />}
          {tariffs.isError && <Alert color="red">Не удалось загрузить тарифы</Alert>}
          <Radio.Group value={selected?.code ?? null} onChange={setCode}>
            <SimpleGrid cols={{ base: 2, sm: 3 }} spacing="xs">
              {tariffs.data?.map((t) => (
                <Radio.Card key={t.code} value={t.code} p="sm" radius="md">
                  <Group wrap="nowrap" align="flex-start" gap="xs">
                    <Radio.Indicator size="xs" mt={4} />
                    <div>
                      <Text size="sm" fw={600}>
                        {tariffTitle(t)}
                      </Text>
                      <Text size="xl" fw={700} lh={1.2}>
                        {usd(t.price_usd)}
                      </Text>
                      <Text size="xs" c="dimmed">
                        {t.duration_s} сек · {t.audio ? "со звуком" : "без звука"}
                      </Text>
                    </div>
                  </Group>
                </Radio.Card>
              ))}
            </SimpleGrid>
          </Radio.Group>
          {selected && (
            <Text size="xs" c="dimmed" mt={6}>
              Цена посчитана от модели {shortModel(selected.reference_model)} с запасом на 15 попыток.
              Сервис может выбрать и модель дешевле, если у неё меньше брака.
            </Text>
          )}
        </div>

        <TextInput
          label="Имя или компания"
          placeholder="например, SMM-агентство «Пиксель»"
          maxLength={100}
          value={customer}
          onChange={(e) => setCustomer(e.currentTarget.value)}
        />

        {create.isError && <Alert color="red">{create.error.message}</Alert>}

        <Button size="lg" disabled={!canSubmit} loading={create.isPending} onClick={submit}>
          {selected ? `Заказать за ${usd(selected.price_usd)}` : "Заказать"}
        </Button>
        <Text size="xs" c="dimmed" ta="center">
          Оплата только за принятый ролик. Не получилось в пределах лимита — вы не платите ничего.
        </Text>
      </Stack>
    </Paper>
  );
}
