import { apiClient, unwrap } from './client';
import type { ApiEnvelope, Ticket, TicketCreatePayload, TicketUpdatePayload } from '@/types/api';

export const ticketsApi = {
  list: () => unwrap(apiClient.get<ApiEnvelope<Ticket[]>>('/api/tickets')),

  get: (id: number | string) => unwrap(apiClient.get<ApiEnvelope<Ticket>>(`/api/tickets/${id}`)),

  create: (payload: TicketCreatePayload) =>
    unwrap(apiClient.post<ApiEnvelope<Ticket>>('/api/tickets', payload)),

  update: (id: number | string, payload: TicketUpdatePayload) =>
    unwrap(apiClient.patch<ApiEnvelope<Ticket>>(`/api/tickets/${id}`, payload)),
};
