import { Button } from '@/components/ui/button'

export default function AgentList() {

    function handleClick(agent_id) {
        callAction(Object.assign({"name": "fetch", "payload": {id: agent_id}}))
    }

    const agent_list = props["data"].map(agent=><li><span>ID: <a href="javascrip:void(0);" onClick={()=>handleClick(agent.id)}>{agent.id}</a>  Name: {agent.name}</span></li>) 
    return (
        <>
            <ul>
                {agent_list}
            </ul>
        </>
    )
}