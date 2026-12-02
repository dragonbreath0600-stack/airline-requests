#!/usr/bin/env bash
B=http://localhost:8080
H='Content-Type: application/json'

curl -s -X POST $B/flights -H "$H" -d '{"number":"SU100","origin":"SVO","destination":"LED","departure":"2026-12-20T09:00:00Z","seats":2}'; echo
curl -s -X POST $B/requests -H "$H" -d '{"passengerName":"Ivan Petrov","email":"ivan@mail.com","flightId":1,"type":"booking","seats":2}'; echo
curl -s "$B/requests?status=NEW"; echo
curl -s -X PATCH $B/requests/1/status -H "$H" -d '{"status":"APPROVED"}'; echo
curl -s $B/flights/1; echo
curl -s $B/requests/1; echo
curl -s $B/notifications; echo
curl -s -X POST $B/requests -H "$H" -d '{"passengerName":"Anna","email":"anna@mail.com","flightId":1,"type":"booking","seats":1}'; echo
curl -s -X PATCH $B/requests/2/status -H "$H" -d '{"status":"APPROVED"}'; echo
