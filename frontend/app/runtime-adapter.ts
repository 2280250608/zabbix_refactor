import standaloneAdapter from '../adapters/standalone/adapter.js';
import zabbixAdapter from '../adapters/zabbix/adapter.js';
import { createApiClient } from '../shared/core/api-client.js';

const adapter = import.meta.env.DEV
  ? standaloneAdapter
  : zabbixAdapter;

export const runtimeAdapter = adapter;
export const apiClient = createApiClient(adapter);
