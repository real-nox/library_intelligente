// En local, le frontend (Apache/XAMPP, Live Server...) et FastAPI (port 8000)
// sont deux serveurs différents : il faut donner l'adresse complète de l'API.
// En ligne, on garde des adresses relatives (/api/...).
const EN_LOCAL = ["localhost", "127.0.0.1"].includes(location.hostname);
const API_BASE = EN_LOCAL ? "http://" + location.hostname + ":8000" : "";

let APIS = {
  API_ADMIN: API_BASE + "/api/admin",
  API_BOOKS: API_BASE + "/api/books",
  API_CHAT: API_BASE + "/api/chat",
  API_SEARCH: API_BASE + "/api/search",
  API_HISTORY: API_BASE + "/api/history",
  API_ORDERS: API_BASE + "/api/orders", // POST : crée la commande
};
