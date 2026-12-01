import { Badge, Paper, Table, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";

import { api, usd } from "./api";
import { orderStatus } from "./labels";

export function RecentOrders({ onSelect }: { onSelect: (id: string) => void }) {
  // Same pace as the order panel while something is running, otherwise the two disagree.
  const orders = useQuery({
    queryKey: ["orders"],
    queryFn: api.recentOrders,
    refetchInterval: (q) => (q.state.data?.some((o) => o.status === "in_progress") ? 1500 : 4000),
  });
  if (!orders.data?.length) return null;

  return (
    <Paper withBorder p="lg" radius="lg">
      <Title order={4} mb="sm">
        Последние заказы
      </Title>
      <Table.ScrollContainer minWidth={640}>
        <Table highlightOnHover verticalSpacing="xs">
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Промпт</Table.Th>
              <Table.Th>Тариф</Table.Th>
              <Table.Th>Статус</Table.Th>
              <Table.Th ta="right">Попыток</Table.Th>
              <Table.Th ta="right">Потрачено</Table.Th>
              <Table.Th ta="right">Клиент платит</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {orders.data.map((o) => (
              <Table.Tr key={o.id} style={{ cursor: "pointer" }} onClick={() => onSelect(o.id)}>
                <Table.Td maw={320}>
                  <Text size="sm" truncate>
                    {o.prompt}
                  </Text>
                </Table.Td>
                <Table.Td>{o.tariff_code}</Table.Td>
                <Table.Td>
                  <Badge color={orderStatus[o.status].color} variant="light">
                    {orderStatus[o.status].label}
                  </Badge>
                </Table.Td>
                <Table.Td ta="right">{o.attempts.length}</Table.Td>
                <Table.Td ta="right">{usd(o.spent_usd)}</Table.Td>
                <Table.Td ta="right" fw={600}>
                  {usd(o.amount_due_usd)}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>
    </Paper>
  );
}
