// Only for the cloud's compile check: the four calls of TDLib's JSON interface that the app uses, so that the sources can be checked without the library.
int td_create_client_id(void);
void td_send(int client_id, const char *request);
const char *td_receive(double timeout);
const char *td_execute(const char *request);
