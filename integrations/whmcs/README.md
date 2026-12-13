# WHMCS Server Provisioning Module

Copy `modules/servers/hostingpanel/hostingpanel.php` into your WHMCS installation under:
`<WHMCS_ROOT>/modules/servers/hostingpanel/hostingpanel.php`

In WHMCS Admin -> **System Settings -> Servers -> Add New Server**:
1. Set **Hostname** to your Control Plane domain (e.g. `panel.aaren.bond`).
2. Select **Module**: `Hosting Control Panel`.
3. Paste the **WHMCS API Token** generated in `/dashboard/whmcs` into **Access Hash**.
4. Click **Test Connection** to verify `/api/v1/whmcs/provision` responds.
