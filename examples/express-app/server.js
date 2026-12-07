'use strict';
const app = require('./app');
const port = Number(process.env.PORT || 8080);
app.listen(port, () => console.log(`listening on ${port}`));
