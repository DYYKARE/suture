'use strict';
const express = require('express');
const jwt = require('jsonwebtoken');
const _ = require('lodash');
const crypto = require('crypto');

// per-process random key unless one is provided; nothing secret lives in the repo
const SECRET = process.env.DEMO_JWT_SECRET || crypto.randomBytes(32).toString('hex');

const app = express();
app.use(express.json());

app.get('/health', (req, res) => res.json({ status: 'ok' }));

app.post('/token', (req, res) => {
  const claims = _.pick(req.body || {}, ['sub', 'role']);
  if (!claims.sub) return res.status(400).json({ error: 'sub required' });
  const token = jwt.sign(claims, SECRET, { algorithm: 'HS256', expiresIn: '5m' });
  res.json({ token });
});

app.get('/me', (req, res) => {
  const auth = req.get('authorization') || '';
  try {
    const claims = jwt.verify(auth.replace(/^Bearer /, ''), SECRET, { algorithms: ['HS256'] });
    res.json(_.pick(claims, ['sub', 'role']));
  } catch (e) {
    res.status(401).json({ error: 'invalid token' });
  }
});

module.exports = app;
