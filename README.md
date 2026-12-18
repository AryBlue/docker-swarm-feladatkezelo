# Feladatkezelő – Docker Swarm projekt

Egyszerű, háromrétegű webes feladatkezelő, amely Docker Swarmban fut, és nyilvános URL-en érhető el. A felhasználó új feladatot vehet fel, és listázhatja a korábban rögzítetteket. Az oldal alján látszik, melyik frontend- és backend-konténer szolgálta ki a kérést, így a terheléselosztás szemmel követhető.

- **Nyilvános URL:** `https://liberty-atomic-venues-gods.trycloudflare.com/` (ideiglenes, lásd: Ismert korlátozások)
- **Repository:** https://github.com/AryBlue/docker-swarm-feladatkezelo
- **Image-ek:** `justthebluest/feladat-frontend:1.1`, `justthebluest/feladat-backend:1.2` (Docker Hub)

## Architektúra

```mermaid
flowchart LR
    U[Böngésző] -->|HTTPS| T[Cloudflare Quick Tunnel]
    T -->|localhost:8080| F
    subgraph Swarm node - appnet overlay hálózat
        F[frontend<br/>nginx, 2 replika<br/>publikált port: 8080] -->|/api| B[backend<br/>Flask API, 2 replika]
        B -->|SQL| D[(db<br/>PostgreSQL, 1 replika)]
        D --- V[(projekt_dbdata volume)]
        S[db_password secret] -.-> B
        S -.-> D
    end
```

| Service | Szerep | Image | Replika | Publikált port |
| --- | --- | --- | --- | --- |
| frontend | Weboldal, az `/api` kérések továbbítása a backendnek, a `/whoami` címen a kiszolgáló konténer neve (nginx) | saját: `feladat-frontend:1.1` | 2 | 8080 → 80 |
| backend | REST API: `GET /api/tasks`, `POST /api/tasks`, `GET /api/health` (Flask + gunicorn) | saját: `feladat-backend:1.2` | 2 | nincs |
| db | Tartós adattárolás (`tasks` tábla) | `postgres:16.4-alpine` | 1 | nincs |

A service-ek a közös `appnet` overlay hálózaton, név alapján érik el egymást (`backend`, `db`). Kívülről csak a frontend érhető el. Minden service-nek van healthchecke és `on-failure` újraindítási szabálya. Az időpontokat az adatbázis UTC-ben tárolja, a böngésző a felhasználó helyi idejére váltja át.

## Projektstruktúra

```text
├── backend/
│   ├── app.py            # Flask API
│   ├── requirements.txt  # rögzített Python-csomagverziók
│   └── Dockerfile
├── frontend/
│   ├── index.html        # felhasználói felület
│   ├── nginx.conf        # reverse proxy beállítás
│   └── Dockerfile
├── stack.yml             # Swarm stackfájl
└── README.md
```

## Előfeltételek

- Docker (Swarm módban), itt: GitHub Codespaces
- Docker Hub fiók (az image-ek tárolásához)
- `cloudflared` a nyilvános eléréshez

## Build és deploy

```bash
# 1. Image-ek buildelése és feltöltése
docker login -u justthebluest
docker build -t justthebluest/feladat-backend:1.2 ./backend
docker build -t justthebluest/feladat-frontend:1.1 ./frontend
docker push justthebluest/feladat-backend:1.2
docker push justthebluest/feladat-frontend:1.1

# 2. Swarm létrehozása
docker swarm init
docker node ls

# 3. Adatbázis-jelszó Docker secretként (nem kerül a repóba)
printf '<jelszó>' | docker secret create db_password -

# 4. Stack telepítése és ellenőrzése
docker stack deploy -c stack.yml projekt
docker stack services projekt
docker stack ps projekt

# 5. Nyilvános elérés
curl -L -o cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
chmod +x cloudflared
./cloudflared tunnel --url http://127.0.0.1:8080
```

## Tesztelés

| Teszt | Parancs / lépés | Elvárt eredmény |
| --- | --- | --- |
| Funkcionális | Feladat felvétele a weboldalon, majd frissítés | A feladat megjelenik a listában |
| Skálázás | `docker service scale projekt_backend=3` | `docker service ls`: 3/3 |
| Hibatűrés | `docker rm -f <backend konténer ID>`, majd `docker service ps projekt_backend` | A Swarm új taskot indít a törölt helyett |
| Perzisztencia | `docker service update --force projekt_db` | Az új db-konténerrel is megvannak a korábbi feladatok |
| Külső elérés | A nyilvános URL megnyitása mobilinternetről | Az oldal betölt és használható |

## Biztonság

- Az adatbázis-jelszó Docker secretként érhető el (`/run/secrets/db_password`), a repóban sehol nem szerepel.
- Csak a webes belépési pont (8080) publikált, a backend és az adatbázis csak a belső overlay hálózaton érhető el.
- Az alkalmazás csak tesztadatot tartalmaz. A bemutató után a tunnel leáll.

## Ismert korlátozások

- Egyetlen Swarm-node van, ezért node kiesése ellen nincs védelem. A hibatűrési teszt konténerszintű helyreállást bizonyít.
- A TryCloudflare-cím ideiglenes: újraindításkor új címet kap, és csak addig él, amíg a gép és a tunnel fut.
- Az adatbázis egy replikán fut, nincs replikáció és mentés.
- Nincs felhasználókezelés, a feladatok nem törölhetők.
