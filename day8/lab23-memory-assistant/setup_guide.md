# Lab 23: MongoDB Atlas Setup Guide

## 1. Create a MongoDB Atlas project

1. Go to [MongoDB Atlas](https://cloud.mongodb.com/).
2. Sign up or log in.
3. Create a new project named `Meteoros-Day8-Labs`.
4. Open the project overview.

## 2. Create a Free cluster

1. Click **Create**.
2. Select the **Free (M0)** cluster tier.
3. Enter the cluster name: `Meteoros-Day8-Labs`.
4. Select **Azure** as the cloud provider.
5. Select **Pune (Central India)** as the region.
6. Keep **Automate security setup** enabled.
7. Click **Create Deployment**.

## 3. Configure connection security

During the connection setup:

1. Allow your current IP address when prompted.
2. Atlas automatically creates a database user.
3. Save the generated database username and password securely.

**Important:** These credentials are different from your MongoDB Atlas login credentials.

## 4. Get the MongoDB connection string

1. Click **Choose a connection method**.
2. Select **Drivers**.
3. Choose:
   - Language: `Python`
   - Client Library: `PyMongo (Synchronous)`
4. Keep network compression disabled.
5. Copy the connection string.

It looks like:

```ini
mongodb+srv://<db_username>:<db_password>@meteoros-day8-labs.xxxxx.mongodb.net/
```

Replace:
- `<db_username>` with your database username.
- `<db_password>` with your database password.

If your password contains special characters, URL-encode them before using the URI.


## 5. Configure the `.env` file

Add the following configuration to your Day 8 lab `.env` file:

```ini
# Lab 23
MONGODB_URI=mongodb+srv://<db_username>:<db_password>@meteoros-day8-labs.xxxxx.mongodb.net/
PARTICIPANT_ID=<your first name and VM number, for example asha07>
```

> [!TIP]
> Replace the MongoDB credentials with your actual values.
> Each participant must use a unique PARTICIPANT_ID, based on their name and VM number.

## 6. Fix MongoDB Atlas IP Access

1. Return to [MongoDB Atlas](https://cloud.mongodb.com/).
2. From the left sidebar, navigate to **Security → Database & Network Access → IP Access List**.
3. Open PowerShell inside your VM and run:

   ```powershell
   (Invoke-RestMethod -Uri "https://api.ipify.org").Trim()
   ```

4. Copy the public IP address returned by the command.
5. Return to MongoDB Atlas → **IP Access List** → **Add IP Address**.
6. Enter the following details:

   | Field | Value |
   |---|---|
   | Access List Entry | `<YOUR_VM_PUBLIC_IP>/32` |
   | Comment | `Lab VM Access` |
   | Temporary | Select an appropriate expiry |

7. Click **Confirm** and wait until the entry status becomes **Active**.
8. Rerun the MongoDB connection verification command.

> [!IMPORTANT]
> Each participant must use their own VM's public IP address. Do not copy another participant's IP address.
