# Installation — Ubuntu 22.04 (VirtualBox)

Recommandé : 4 vCPU, 8 Go de RAM (Fabric compris), 30 Go de disque, carte réseau host-only sur 192.168.163.0/24.

## 1. 5G Nexus (service systemd)

```bash
git clone https://github.com/khadijabensaad/5g-nexus-intelligence.git ~/5G-NEXUS
cd ~/5G-NEXUS
bash deploy/ubuntu/install.sh          # Python venv, build React, service nexus-backend
sudo ufw allow 8000/tcp                 # si ufw est actif
```

Interface : `http://<IP-VM>:8000`. Logs : `journalctl -u nexus-backend -f`.

Sans Internet sur la VM : `bash deploy/ubuntu/install.sh --offline` (wheels préparées) et copier `frontend/dist` compilé sous Windows.

## 2. Hyperledger Fabric (même VM que le backend)

```bash
bash deploy/fabric/setup_fabric.sh
bash deploy/fabric/fabric_proof.sh
sudo systemctl restart nexus-backend
```

Voir `GUIDE_BLOCKCHAIN_FABRIC.md`.

## 3. Collecteurs sur les VM du laboratoire

Copier `collector/` sur VM1 (Open5GS) et VM2 (UERANSIM), puis :

```bash
cp collector_config.example.json collector_config.json   # adapter backend_url, chemins des logs, UE
python3 nexus_collector.py --config collector_config.json --mode core    # VM1
python3 nexus_collector.py --config collector_config.json --mode ue      # VM2
```

## 4. Docker (alternative au service systemd)

```bash
docker compose up -d --build
```

## 5. Vérifications

```bash
curl -s http://127.0.0.1:8000/api/health
cd backend && .venv/bin/python tests/test_core.py && .venv/bin/python tests/test_v3.py
```

Dans le navigateur de la VM : si le rendu est logiciel (llvmpipe), la scène 3D propose la vue 2D.
