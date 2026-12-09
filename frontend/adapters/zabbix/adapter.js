const adapter = {
  name: 'zabbix',
  supportsAuthenticatedActions: true,

  buildApiUrl(path, query = '') {
    return (
      `zabbix.php?action=fleet.api` +
      `&path=${encodeURIComponent(path)}` +
      `&query=${encodeURIComponent(query ? `?${query}` : '')}`
    );
  }
};

export default adapter;
