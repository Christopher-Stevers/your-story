#!/bin/sh
# Script to configure Conduktor cluster after it initializes
# This ensures the cluster uses the correct Kafka bootstrap servers

echo "Waiting for Conduktor to initialize..."
sleep 30

# Update the default 'admin' cluster to use the correct Kafka bootstrap servers
until psql -h postgres -U postgres -d conduktor -c "SELECT 1 FROM cdk_admin.shared_clusters WHERE name = 'admin';" 2>/dev/null | grep -q 1; do
  echo "Waiting for Conduktor cluster to be created..."
  sleep 5
done

echo "Configuring Conduktor cluster..."
psql -h postgres -U postgres -d conduktor -c "
  UPDATE cdk_admin.shared_clusters 
  SET bootstrap_servers = 'kafka:29092', 
      zookeeper_server = 'zookeeper:2181',
      updated_at = NOW()
  WHERE name = 'admin' AND bootstrap_servers != 'kafka:29092';
"

echo "Conduktor cluster configured with bootstrap_servers: kafka:29092"


