-- Migration à exécuter après orders.sql
alter table commande_items alter column commande_id set not null;

-- lien vers produits ; si un produit est supprimé, la ligne de commande reste (titre et prix sont conservés)
alter table commande_items alter column produit_id drop not null;
alter table commande_items add constraint commande_items_produit_fk
  foreign key (produit_id) references produits(id) on delete set null;

create index on commande_items (commande_id);
create index on commandes (created_at desc);
create index on commandes (statut);
alter table commandes add column if not exists updated_at timestamptz default now();

-- données personnelles : personne ne lit ces tables avec la clé publique
alter table commandes enable row level security;
alter table commande_items enable row level security;